from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, cast
from urllib.parse import urlsplit

import httpx
import keyring
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import AppSetting

ProviderId = Literal["openai", "anthropic", "gemini", "xai", "deepseek", "custom"]
FreeStatus = Literal["free", "paid", "unknown"]
AssistantTone = Literal["formal", "casual", "super_memes", "great_wizard"]

KEYRING_SERVICE = "CodeAtlas AI"
SETTING_PROVIDER = "ai_provider"
SETTING_CUSTOM_BASE_URL = "ai_custom_base_url"
SETTING_CUSTOM_IS_FREE = "ai_custom_is_free"
SETTING_MODEL = "ai_model"
SETTING_ASSISTANT_TONE = "ai_assistant_tone"
DEFAULT_ASSISTANT_TONE: AssistantTone = "casual"

PROVIDER_DEFAULTS: dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "xai": "https://api.x.ai/v1",
    "deepseek": "https://api.deepseek.com",
    "custom": "",
}
PROVIDER_LABELS: dict[str, str] = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "gemini": "Google Gemini",
    "xai": "xAI",
    "deepseek": "DeepSeek",
    "custom": "Custom OpenAI-compatible",
}

# Google does not expose free-tier status in its model-list response.
GEMINI_FREE_TIER_MODELS = {
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
}


class AIProviderError(RuntimeError):
    pass


class AIProviderConfigurationError(AIProviderError):
    pass


class AIProviderCredentialStoreError(AIProviderError):
    pass


@dataclass(frozen=True)
class AIProviderConfig:
    provider: ProviderId
    base_url: str
    model: str
    api_key: str | None
    custom_is_free: bool


@dataclass(frozen=True)
class AIModelOption:
    id: str
    free_status: FreeStatus


def _setting_value(db: Session, key: str) -> str | None:
    row = db.get(AppSetting, key)
    return row.value if row else None


def _save_setting(db: Session, key: str, value: str) -> None:
    row = db.get(AppSetting, key)
    if row:
        row.value = value
    else:
        db.add(AppSetting(key=key, value=value))


def _credential_backend():
    try:
        backend = keyring.get_keyring()
    except keyring.errors.KeyringError as exc:
        raise AIProviderCredentialStoreError(
            "The operating-system credential store is unavailable."
        ) from exc
    if backend.priority <= 0:
        raise AIProviderCredentialStoreError(
            "No secure operating-system credential store is available."
        )
    return backend


def _read_api_key(provider: str) -> str | None:
    try:
        _credential_backend()
        return keyring.get_password(KEYRING_SERVICE, provider)
    except keyring.errors.KeyringError as exc:
        raise AIProviderCredentialStoreError(
            "Unable to read the provider key from the operating-system credential store."
        ) from exc


def get_provider_config(db: Session) -> AIProviderConfig:
    saved_provider = _setting_value(db, SETTING_PROVIDER)
    provider = saved_provider or ("custom" if settings.ai_base_url else "openai")
    if provider not in PROVIDER_DEFAULTS:
        raise AIProviderError("The saved AI provider is invalid.")

    custom_base_url = _setting_value(db, SETTING_CUSTOM_BASE_URL)
    if provider == "custom":
        base_url = custom_base_url or settings.ai_base_url or ""
    else:
        base_url = PROVIDER_DEFAULTS[provider]

    saved_model = _setting_value(db, SETTING_MODEL)
    model = saved_model if saved_model is not None else (
        settings.ai_model
        if saved_provider is None and settings.ai_base_url
        else ""
    )

    api_key = _read_api_key(provider)
    if provider == "custom" and saved_provider is None and not api_key:
        api_key = settings.ai_api_key or None

    return AIProviderConfig(
        provider=cast(ProviderId, provider),
        base_url=base_url,
        model=model,
        api_key=api_key,
        custom_is_free=_setting_value(db, SETTING_CUSTOM_IS_FREE) == "true",
    )


def save_provider_settings(
    db: Session,
    provider: ProviderId,
    custom_base_url: str | None,
    api_key: str | None,
    clear_api_key: bool,
    custom_is_free: bool,
) -> AIProviderConfig:
    api_key = api_key.strip() if api_key is not None else None
    if not api_key:
        api_key = None
    if api_key and clear_api_key:
        raise AIProviderConfigurationError("Enter a key or clear the saved key, not both.")

    if provider == "custom":
        base_url = validate_custom_base_url(custom_base_url or "")
    else:
        base_url = PROVIDER_DEFAULTS[provider]

    old_provider = _setting_value(db, SETTING_PROVIDER)
    if old_provider is None:
        old_provider = "custom" if settings.ai_base_url else "openai"
    old_base_url = _setting_value(db, SETTING_CUSTOM_BASE_URL)
    if old_provider == "custom" and old_base_url is None:
        old_base_url = settings.ai_base_url or ""
    configuration_changed = old_provider != provider or (
        provider == "custom" and old_base_url != base_url
    )
    if configuration_changed:
        model_setting = db.get(AppSetting, SETTING_MODEL)
        if model_setting:
            db.delete(model_setting)
    elif (
        provider == "custom"
        and _setting_value(db, SETTING_MODEL) is None
        and settings.ai_base_url
    ):
        _save_setting(db, SETTING_MODEL, settings.ai_model)

    existing_key = _read_api_key(provider)
    if api_key:
        try:
            _credential_backend()
            keyring.set_password(KEYRING_SERVICE, provider, api_key)
        except keyring.errors.KeyringError as exc:
            raise AIProviderCredentialStoreError(
                "Unable to save the key in the operating-system credential store."
            ) from exc
    elif clear_api_key:
        if existing_key:
            try:
                keyring.delete_password(KEYRING_SERVICE, provider)
            except keyring.errors.KeyringError as exc:
                raise AIProviderCredentialStoreError(
                    "Unable to remove the key from the operating-system credential store."
                ) from exc
    elif (
        provider == "custom"
        and not existing_key
        and settings.ai_api_key
    ):
        try:
            _credential_backend()
            keyring.set_password(KEYRING_SERVICE, provider, settings.ai_api_key)
        except keyring.errors.KeyringError as exc:
            raise AIProviderCredentialStoreError(
                "Unable to migrate the legacy custom endpoint key into the operating-system credential store."
            ) from exc

    _save_setting(db, SETTING_PROVIDER, provider)
    _save_setting(db, SETTING_CUSTOM_BASE_URL, base_url if provider == "custom" else "")
    _save_setting(db, SETTING_CUSTOM_IS_FREE, "true" if custom_is_free else "false")
    db.commit()
    return get_provider_config(db)


def save_selected_model(db: Session, model: str) -> None:
    _save_setting(db, SETTING_MODEL, model)
    db.commit()


def get_assistant_tone(db: Session) -> AssistantTone:
    tone = _setting_value(db, SETTING_ASSISTANT_TONE)
    if tone is None:
        return DEFAULT_ASSISTANT_TONE
    if tone not in {"formal", "casual", "super_memes", "great_wizard"}:
        raise AIProviderError("The saved Astra speaking style is invalid.")
    return cast(AssistantTone, tone)


def save_assistant_tone(db: Session, tone: AssistantTone) -> None:
    _save_setting(db, SETTING_ASSISTANT_TONE, tone)
    db.commit()


def validate_custom_base_url(value: str) -> str:
    base_url = value.strip().rstrip("/")
    try:
        parsed = urlsplit(base_url)
        hostname = parsed.hostname
        parsed.port
    except ValueError as exc:
        raise AIProviderConfigurationError("Enter a valid custom base URL.") from exc

    if (
        parsed.scheme not in {"http", "https"}
        or not hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise AIProviderConfigurationError(
            "Use an HTTP(S) base URL without embedded credentials, query, or fragment."
        )
    if parsed.scheme == "http" and hostname.lower() not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise AIProviderConfigurationError("Use HTTPS for non-local custom endpoints.")
    if base_url.endswith("/chat/completions") or base_url.endswith("/models"):
        raise AIProviderConfigurationError(
            "Enter the API base URL, not a specific endpoint path."
        )
    return base_url


def _headers(config: AIProviderConfig) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if config.provider == "gemini":
        if config.api_key:
            headers["x-goog-api-key"] = config.api_key
    elif config.provider == "anthropic":
        if config.api_key:
            headers["x-api-key"] = config.api_key
        headers["anthropic-version"] = "2023-06-01"
    elif config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    return headers


def _status_for_model(config: AIProviderConfig, item: dict) -> FreeStatus:
    if config.provider == "gemini":
        model_id = item.get("name", "").removeprefix("models/")
        return "free" if model_id in GEMINI_FREE_TIER_MODELS else "unknown"
    if config.provider == "xai":
        prices = [
            item.get("prompt_text_token_price"),
            item.get("completion_text_token_price"),
        ]
        numeric_prices = [price for price in prices if isinstance(price, (int, float))]
        if len(numeric_prices) == 2:
            return "free" if all(price == 0 for price in numeric_prices) else "paid"
        return "unknown"
    if config.provider in {"openai", "anthropic", "deepseek"}:
        return "paid"
    return "free" if config.custom_is_free else "unknown"


async def list_provider_models(config: AIProviderConfig) -> list[AIModelOption]:
    if not config.base_url:
        raise AIProviderConfigurationError("Configure a provider base URL first.")
    if config.provider != "custom" and not config.api_key:
        raise AIProviderConfigurationError(
            f"An API key is required for {PROVIDER_LABELS[config.provider]}."
        )

    endpoint = (
        "/language-models"
        if config.provider == "xai"
        else "/models"
    )
    params = {"pageSize": 1000} if config.provider == "gemini" else None

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0, connect=5.0)
        ) as client:
            entries: list[object] = []
            page_token = None
            while True:
                page_params: dict[str, str | int] = dict(params or {})
                if page_token:
                    page_params["pageToken"] = page_token
                response = await client.get(
                    f"{config.base_url.rstrip('/')}{endpoint}",
                    headers=_headers(config),
                    params=page_params or None,
                )
                response.raise_for_status()
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise AIProviderError(
                        "The provider returned invalid JSON while loading models."
                    ) from exc
                if not isinstance(payload, dict):
                    raise AIProviderError(
                        "The provider returned an unsupported models response."
                    )
                page_entries = payload.get(
                    "models" if config.provider in {"gemini", "xai"} else "data"
                )
                if not isinstance(page_entries, list):
                    raise AIProviderError(
                        "The provider returned an unsupported models response."
                    )
                entries.extend(page_entries)
                page_token = (
                    payload.get("nextPageToken")
                    if config.provider == "gemini"
                    else None
                )
                if not page_token:
                    break
    except httpx.TimeoutException as exc:
        raise AIProviderError("Timed out while loading models from the provider.") from exc
    except httpx.HTTPStatusError as exc:
        raise AIProviderError(
            f"The provider returned HTTP {exc.response.status_code} while loading models."
        ) from exc
    except httpx.RequestError as exc:
        raise AIProviderError("Could not reach the configured provider.") from exc

    models: dict[str, AIModelOption] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        model_id = item.get("name") if config.provider == "gemini" else item.get("id")
        if not isinstance(model_id, str) or not model_id.strip():
            continue
        if (
            config.provider in {"openai", "custom"}
            and "embed" in model_id.lower()
        ):
            continue
        if config.provider == "gemini":
            model_id = model_id.removeprefix("models/")
            methods = item.get("supportedGenerationMethods")
            if isinstance(methods, list) and "generateContent" not in methods:
                continue
        models[model_id] = AIModelOption(
            id=model_id,
            free_status=_status_for_model(config, item),
        )
    return sorted(models.values(), key=lambda item: item.id.lower())
