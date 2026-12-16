import asyncio

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.database import Base
from backend.app.models import AppSetting
from backend.app.services import ai, ai_providers
from backend.app.services.ai_providers import AIProviderConfig, AssistantTone


def _session() -> tuple[Session, object]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return Session(engine), engine


def test_provider_key_is_saved_in_keyring_not_database(monkeypatch) -> None:
    secrets: dict[str, str] = {}
    backend = type("Backend", (), {"priority": 1})()
    monkeypatch.setattr(ai_providers.keyring, "get_keyring", lambda: backend)
    monkeypatch.setattr(
        ai_providers.keyring,
        "get_password",
        lambda service, username: secrets.get(username),
    )
    monkeypatch.setattr(
        ai_providers.keyring,
        "set_password",
        lambda service, username, password: secrets.__setitem__(username, password),
    )

    db, engine = _session()
    try:
        config = ai_providers.save_provider_settings(
            db,
            "openai",
            None,
            "unit-test-key",
            False,
            False,
        )
        assert config.api_key == "unit-test-key"
        assert secrets == {"openai": "unit-test-key"}
        assert all(
            "unit-test-key" not in setting.value
            for setting in db.query(AppSetting).all()
        )
    finally:
        db.close()
        engine.dispose()


def test_saving_legacy_custom_settings_preserves_environment_model(monkeypatch) -> None:
    backend = type("Backend", (), {"priority": 1})()
    monkeypatch.setattr(ai_providers.keyring, "get_keyring", lambda: backend)
    monkeypatch.setattr(ai_providers.keyring, "get_password", lambda service, username: None)
    monkeypatch.setattr(
        ai_providers.settings,
        "ai_base_url",
        "http://127.0.0.1:1234/v1",
    )
    monkeypatch.setattr(ai_providers.settings, "ai_api_key", None)
    monkeypatch.setattr(ai_providers.settings, "ai_model", "legacy-model")

    db, engine = _session()
    try:
        config = ai_providers.save_provider_settings(
            db,
            "custom",
            "http://127.0.0.1:1234/v1",
            None,
            False,
            True,
        )
        assert config.model == "legacy-model"
        assert db.get(AppSetting, ai_providers.SETTING_MODEL).value == "legacy-model"
    finally:
        db.close()
        engine.dispose()


def test_custom_endpoint_validation_requires_https_for_remote_hosts() -> None:
    assert (
        ai_providers.validate_custom_base_url("http://127.0.0.1:1234/v1")
        == "http://127.0.0.1:1234/v1"
    )
    with pytest.raises(ai_providers.AIProviderConfigurationError, match="HTTPS"):
        ai_providers.validate_custom_base_url("http://example.com/v1")


@pytest.mark.parametrize(
    ("provider", "base_url", "expected_path"),
    [
        ("openai", "https://api.openai.com/v1", "/chat/completions"),
        ("xai", "https://api.x.ai/v1", "/chat/completions"),
        ("deepseek", "https://api.deepseek.com", "/chat/completions"),
        ("custom", "http://127.0.0.1:1234/v1", "/chat/completions"),
        ("anthropic", "https://api.anthropic.com/v1", "/messages"),
        ("gemini", "https://generativelanguage.googleapis.com/v1beta", "/models/test-model:generateContent"),
    ],
)
def test_chat_uses_provider_specific_api_contract(
    monkeypatch,
    provider: str,
    base_url: str,
    expected_path: str,
) -> None:
    captured: dict = {}

    async def fake_post_json(url, payload, headers):
        captured.update(url=url, payload=payload, headers=headers)
        if provider == "anthropic":
            return {"content": [{"type": "text", "text": "answer"}]}
        if provider == "gemini":
            return {
                "candidates": [
                    {"content": {"parts": [{"text": "answer"}]}}
                ]
            }
        return {"choices": [{"message": {"content": "answer"}}]}

    monkeypatch.setattr(ai, "_post_json", fake_post_json)
    config = AIProviderConfig(
        provider=provider,  # type: ignore[arg-type]
        base_url=base_url,
        model="test-model",
        api_key=None if provider == "custom" else "unit-test-key",
        custom_is_free=False,
    )

    answer, _, used_model = asyncio.run(
        ai.answer_question(
            {},
            "question",
            "project",
            None,
            provider_config=config,
        )
    )

    assert answer == "answer"
    assert used_model == "test-model"
    assert captured["url"].endswith(expected_path)
    if provider == "gemini":
        assert captured["url"].endswith("test-model:generateContent")
    else:
        assert captured["payload"]["model"] == "test-model"
    if provider == "anthropic":
        assert captured["headers"]["x-api-key"] == "unit-test-key"
        assert captured["headers"]["anthropic-version"] == "2023-06-01"
    elif provider == "gemini":
        assert captured["headers"]["x-goog-api-key"] == "unit-test-key"
    elif provider == "custom":
        assert "Authorization" not in captured["headers"]


@pytest.mark.parametrize(
    ("tone", "expected_instruction"),
    [
        ("formal", "formal, professional tone"),
        ("casual", "friendly, relaxed, conversational tone"),
        ("super_memes", "extremely informal, meme-heavy"),
        ("great_wizard", "wise, theatrical wizard"),
    ],
)
def test_assistant_tone_is_included_in_the_system_prompt(
    monkeypatch,
    tone: AssistantTone,
    expected_instruction: str,
) -> None:
    captured: dict = {}

    async def fake_post_json(url, payload, headers):
        captured["system_prompt"] = payload["messages"][0]["content"]
        return {"choices": [{"message": {"content": "answer"}}]}

    monkeypatch.setattr(ai, "_post_json", fake_post_json)
    config = AIProviderConfig(
        provider="custom",
        base_url="http://127.0.0.1:1234/v1",
        model="test-model",
        api_key=None,
        custom_is_free=False,
    )

    asyncio.run(
        ai.answer_question(
            {},
            "question",
            "project",
            None,
            provider_config=config,
            assistant_tone=tone,
        )
    )

    assert expected_instruction in captured["system_prompt"]
    assert "Cite file and line evidence" in captured["system_prompt"]


def test_gemini_model_list_classifies_free_tier_conservatively(monkeypatch) -> None:
    calls = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "models": [
                    {
                        "name": "models/gemini-3.8-flash",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/gemini-4-neon",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/gemini-embedding",
                        "supportedGenerationMethods": ["embedContent"],
                    },
                ]
            }

    class FakeClient:
        def __init__(self, timeout) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback) -> None:
            return None

        async def get(self, url, headers, params=None):
            calls.append((url, headers, params))
            return FakeResponse()

    monkeypatch.setattr(ai_providers.httpx, "AsyncClient", FakeClient)
    config = AIProviderConfig(
        provider="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        model="",
        api_key="unit-test-key",
        custom_is_free=False,
    )

    models = asyncio.run(ai_providers.list_provider_models(config))

    assert [(model.id, model.free_status) for model in models] == [
        ("gemini-3.8-flash", "free"),
        ("gemini-4-neon", "unknown"),
    ]
    assert calls[0][1]["x-goog-api-key"] == "unit-test-key"


def test_xai_model_list_uses_live_pricing_metadata(monkeypatch) -> None:
    calls = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "models": [
                    {
                        "id": "grok-paid",
                        "prompt_text_token_price": 100,
                        "completion_text_token_price": 200,
                    },
                    {
                        "id": "grok-free",
                        "prompt_text_token_price": 0,
                        "completion_text_token_price": 0,
                    },
                ]
            }

    class FakeClient:
        def __init__(self, timeout) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback) -> None:
            return None

        async def get(self, url, headers, params=None):
            calls.append((url, headers))
            return FakeResponse()

    monkeypatch.setattr(ai_providers.httpx, "AsyncClient", FakeClient)
    config = AIProviderConfig(
        provider="xai",
        base_url="https://api.x.ai/v1",
        model="",
        api_key="unit-test-key",
        custom_is_free=False,
    )

    models = asyncio.run(ai_providers.list_provider_models(config))

    assert [(model.id, model.free_status) for model in models] == [
        ("grok-free", "free"),
        ("grok-paid", "paid"),
    ]
    assert calls[0][0] == "https://api.x.ai/v1/language-models"
    assert calls[0][1]["Authorization"] == "Bearer unit-test-key"


def test_provider_models_are_discovered_from_openai_compatible_endpoint(monkeypatch) -> None:
    calls = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "data": [
                    {"id": "local-model"},
                    {"id": "another-model"},
                    {"id": "text-embedding-model"},
                ]
            }

    class FakeClient:
        def __init__(self, timeout) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback) -> None:
            return None

        async def get(self, url, headers, params=None):
            calls.append((url, headers))
            return FakeResponse()

    monkeypatch.setattr(ai_providers.httpx, "AsyncClient", FakeClient)
    config = AIProviderConfig(
        provider="custom",
        base_url="http://127.0.0.1:1234/v1",
        model="",
        api_key=None,
        custom_is_free=True,
    )

    models = asyncio.run(ai_providers.list_provider_models(config))

    assert [model.id for model in models] == ["another-model", "local-model"]
    assert all(model.free_status == "free" for model in models)
    assert calls[0][0] == "http://127.0.0.1:1234/v1/models"
    assert "Authorization" not in calls[0][1]
