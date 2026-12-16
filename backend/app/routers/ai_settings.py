from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas import AIModelList, AIModelOption, AISettingsResponse, AISettingsUpdate
from backend.app.services.ai_providers import (
    AIProviderConfigurationError,
    AIProviderCredentialStoreError,
    AIProviderError,
    PROVIDER_LABELS,
    PROVIDER_DEFAULTS,
    get_provider_config,
    get_assistant_tone,
    list_provider_models,
    save_assistant_tone,
    save_provider_settings,
    save_selected_model,
)

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _settings_response(db: Session) -> AISettingsResponse:
    try:
        config = get_provider_config(db)
        tone = get_assistant_tone(db)
    except AIProviderCredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    configured = bool(config.base_url) and (
        config.provider == "custom" or bool(config.api_key)
    )
    return AISettingsResponse(
        provider=config.provider,
        provider_label=PROVIDER_LABELS[config.provider],
        configured=configured,
        model=config.model,
        custom_base_url=(
            config.base_url if config.provider == "custom" else ""
        ),
        has_api_key=bool(config.api_key),
        custom_is_free=config.custom_is_free,
        tone=tone,
    )


@router.get("/settings", response_model=AISettingsResponse)
def get_ai_settings(db: Session = Depends(get_db)) -> AISettingsResponse:
    return _settings_response(db)


@router.get("/models", response_model=AIModelList)
async def get_ai_models(
    free_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> AIModelList:
    try:
        config = get_provider_config(db)
        models = await list_provider_models(config)
    except AIProviderConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderCredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if free_only:
        models = [model for model in models if model.free_status == "free"]
    return AIModelList(
        models=[
            AIModelOption(id=model.id, free_status=model.free_status)
            for model in models
        ]
    )


@router.put("/settings", response_model=AISettingsResponse)
async def update_ai_settings(
    request: AISettingsUpdate,
    db: Session = Depends(get_db),
) -> AISettingsResponse:
    try:
        if request.provider is not None:
            if request.provider not in PROVIDER_DEFAULTS:
                raise HTTPException(status_code=422, detail="Unsupported AI provider.")
            save_provider_settings(
                db,
                request.provider,
                request.custom_base_url,
                request.api_key,
                request.clear_api_key,
                request.custom_is_free,
            )
        if request.tone is not None:
            save_assistant_tone(db, request.tone)
        if request.model is not None:
            config = get_provider_config(db)
            if request.provider is None or config.provider != "custom":
                models = await list_provider_models(config)
                if request.model not in {model.id for model in models}:
                    raise HTTPException(
                        status_code=422,
                        detail="Select a model returned by the configured provider.",
                    )
            save_selected_model(db, request.model)
    except AIProviderConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderCredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if request.provider is None and request.model is None and request.tone is None:
        raise HTTPException(status_code=422, detail="No AI settings were provided.")
    return _settings_response(db)
