from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AIProviderId = Literal["openai", "anthropic", "gemini", "xai", "deepseek", "custom"]
AssistantTone = Literal["formal", "casual", "super_memes", "great_wizard"]


class ProjectSummary(BaseModel):
    id: int
    name: str
    status: str
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectDetail(ProjectSummary):
    analysis: dict[str, Any] | None = None


class ProjectList(BaseModel):
    items: list[ProjectSummary]


class AIRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    scope: str = "project"
    node_id: str | None = None
    file: str | None = None
    start_line: int | None = Field(default=None, ge=1)
    end_line: int | None = Field(default=None, ge=1)
    conversation: list[dict[str, str]] = Field(default_factory=list, max_length=20)


class AIResponse(BaseModel):
    answer: str
    evidence: list[dict[str, Any]]
    provider: str


class AISettingsResponse(BaseModel):
    provider: str
    provider_label: str
    configured: bool
    model: str
    custom_base_url: str
    has_api_key: bool
    custom_is_free: bool
    tone: AssistantTone


class AIModelOption(BaseModel):
    id: str
    free_status: str


class AIModelList(BaseModel):
    models: list[AIModelOption]


class AISettingsUpdate(BaseModel):
    provider: AIProviderId | None = None
    tone: AssistantTone | None = None
    custom_base_url: str | None = Field(default=None, max_length=2048)
    api_key: str | None = Field(default=None, max_length=4096)
    clear_api_key: bool = False
    custom_is_free: bool = False
    model: str | None = Field(default=None, min_length=1, max_length=255)


class ImpactRequest(BaseModel):
    component_id: str = Field(min_length=1)
    depth: int = Field(default=3, ge=1, le=8)
    direction: str = "both"
    relationship_types: list[str] | None = None


class ScenarioRequest(BaseModel):
    component_id: str = Field(min_length=1)
    description: str = Field(min_length=1, max_length=4000)
    category: str = "refactor"


class ChangeSetRequest(BaseModel):
    diff: str = Field(min_length=1, max_length=5_000_000)


class ImpactPathRequest(BaseModel):
    component_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    depth: int = Field(default=6, ge=1, le=8)

