import io
import zipfile
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import AppSetting
from backend.app.services.ai import AIProviderError
from backend.app.services.ai_providers import AIModelOption


def test_upload_and_source_api(monkeypatch, tmp_path) -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_db() -> Generator[Session, None, None]:
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    monkeypatch.setattr("backend.app.services.ingestion.settings.data_dir", tmp_path)
    monkeypatch.setattr("backend.app.services.ai_providers.settings.ai_base_url", "http://provider/v1")
    monkeypatch.setattr("backend.app.services.ai_providers.settings.ai_api_key", "legacy-key")
    monkeypatch.setattr("backend.app.services.ai_providers.settings.ai_model", "default-model")
    secrets = {}
    backend = type("Backend", (), {"priority": 1})()
    monkeypatch.setattr(
        "backend.app.services.ai_providers.keyring.get_keyring",
        lambda: backend,
    )
    monkeypatch.setattr(
        "backend.app.services.ai_providers.keyring.get_password",
        lambda service, username: secrets.get(username),
    )
    monkeypatch.setattr(
        "backend.app.services.ai_providers.keyring.set_password",
        lambda service, username, password: secrets.__setitem__(username, password),
    )
    monkeypatch.setattr(
        "backend.app.services.ai_providers.keyring.delete_password",
        lambda service, username: secrets.pop(username),
    )
    selected_models = []
    selected_tones = []

    async def fake_list_provider_models(config):
        return [
            AIModelOption("default-model", "unknown"),
            AIModelOption("test-model", "free"),
        ]

    monkeypatch.setattr(
        "backend.app.routers.ai_settings.list_provider_models",
        fake_list_provider_models,
    )

    async def fake_answer_question(
        analysis,
        question,
        scope,
        node_id,
        source_root=None,
        file_path=None,
        start_line=None,
        end_line=None,
        conversation=None,
        provider_config=None,
        assistant_tone="casual",
    ):
        selected_models.append(provider_config.model)
        selected_tones.append(assistant_tone)
        return "mock answer", [], "test-provider"

    monkeypatch.setattr("backend.app.routers.projects.answer_question", fake_answer_question)

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("app/main.py", "def main():\n    return 'ok'\n")

    try:
        with TestClient(app) as client:
            ai_settings = client.get("/api/ai/settings")
            assert ai_settings.status_code == 200
            assert ai_settings.json()["provider"] == "custom"
            assert ai_settings.json()["provider_label"] == "Custom OpenAI-compatible"
            assert ai_settings.json()["configured"] is True
            assert ai_settings.json()["model"] == "default-model"
            assert ai_settings.json()["custom_base_url"] == "http://provider/v1"
            assert ai_settings.json()["has_api_key"] is True
            assert ai_settings.json()["tone"] == "casual"
            assert "ai_api_key" not in ai_settings.json()

            model_list = client.get("/api/ai/models")
            assert model_list.status_code == 200
            assert model_list.json()["models"] == [
                {"id": "default-model", "free_status": "unknown"},
                {"id": "test-model", "free_status": "free"},
            ]
            free_models = client.get("/api/ai/models?free_only=true")
            assert [model["id"] for model in free_models.json()["models"]] == [
                "test-model",
            ]

            saved_model = client.put(
                "/api/ai/settings",
                json={"model": "test-model"},
            )
            assert saved_model.status_code == 200
            assert saved_model.json()["model"] == "test-model"

            rejected_model = client.put(
                "/api/ai/settings",
                json={"model": "unknown-model"},
            )
            assert rejected_model.status_code == 422
            saved_tone = client.put(
                "/api/ai/settings",
                json={"tone": "great_wizard"},
            )
            assert saved_tone.status_code == 200
            assert saved_tone.json()["tone"] == "great_wizard"
            rejected_tone = client.put(
                "/api/ai/settings",
                json={"tone": "robot"},
            )
            assert rejected_tone.status_code == 422

            response = client.post(
                "/api/projects",
                files={"file": ("sample.zip", archive.getvalue(), "application/zip")},
            )
            assert response.status_code == 201
            project = response.json()
            assert project["status"] == "ready"
            assert project["analysis"]["project"]["file_count"] == 1

            answer = client.post(
                f"/api/projects/{project['id']}/ai",
                json={"question": "Explain main"},
            )
            assert answer.status_code == 200
            assert answer.json()["provider"] == "test-provider"
            assert selected_models[-1] == "test-model"
            assert selected_tones[-1] == "great_wizard"

            async def fail_with_provider_timeout(*args, **kwargs):
                raise AIProviderError("The AI provider timed out.")

            monkeypatch.setattr(
                "backend.app.routers.projects.answer_question",
                fail_with_provider_timeout,
            )
            failed_answer = client.post(
                f"/api/projects/{project['id']}/ai",
                json={"question": "Explain main"},
            )
            assert failed_answer.status_code == 502
            assert failed_answer.json()["detail"] == "The AI provider timed out."
            monkeypatch.setattr(
                "backend.app.routers.projects.answer_question",
                fake_answer_question,
            )

            source = client.get(
                f"/api/projects/{project['id']}/files",
                params={"path": "app/main.py"},
            )
            assert source.status_code == 200
            assert "def main" in source.json()["content"]
            assert project["analysis"]["quality"]["summary"]["total"] >= 0

            component = next(
                node for node in project["analysis"]["graph"]["nodes"]
                if node["type"] in {"function", "class", "file"}
            )
            impact = client.post(
                f"/api/projects/{project['id']}/impact",
                json={"component_id": component["id"], "depth": 3, "direction": "both"},
            )
            assert impact.status_code == 200
            assert "report_id" in impact.json()

            assessment = client.post(
                f"/api/projects/{project['id']}/impact/reports/"
                f"{impact.json()['report_id']}/assessment",
                json={"question": "Assess the impact"},
            )
            assert assessment.status_code == 200
            assert assessment.json()["provider"] == "test-provider"

            scenario = client.post(
                f"/api/projects/{project['id']}/impact/scenario",
                json={
                    "component_id": component["id"],
                    "description": "Replace this public interface",
                    "category": "replacement",
                },
            )
            assert scenario.status_code == 200
            assert scenario.json()["hypothetical"] is True

            change_set = client.post(
                f"/api/projects/{project['id']}/impact/change-set",
                json={"diff": "diff --git a/app/main.py b/app/main.py\n--- a/app/main.py\n+++ b/app/main.py\n@@ -1,1 +1,2 @@\ndef main():\n+    pass\n"},
            )
            assert change_set.status_code == 200
            assert change_set.json()["summary"]["changed_file_count"] == 1

            reports = client.get(f"/api/projects/{project['id']}/impact/reports")
            assert reports.status_code == 200
            assert len(reports.json()["items"]) >= 3

            provider_update = client.put(
                "/api/ai/settings",
                json={"provider": "openai", "api_key": "route-test-key"},
            )
            assert provider_update.status_code == 200
            assert provider_update.json()["provider"] == "openai"
            assert provider_update.json()["has_api_key"] is True
            assert "api_key" not in provider_update.json()
            assert secrets["openai"] == "route-test-key"
            with TestingSession() as verification_db:
                stored_values = [
                    setting.value
                    for setting in verification_db.query(AppSetting).all()
                ]
                assert "route-test-key" not in stored_values

            manual_custom = client.put(
                "/api/ai/settings",
                json={
                    "provider": "custom",
                    "custom_base_url": "http://127.0.0.1:1234/v1",
                    "model": "manual-local-model",
                },
            )
            assert manual_custom.status_code == 200
            assert manual_custom.json()["provider"] == "custom"
            assert manual_custom.json()["model"] == "manual-local-model"
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
