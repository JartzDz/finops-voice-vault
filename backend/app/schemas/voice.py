from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class VoiceIntent(str, Enum):
    GET_DASHBOARD = "get_dashboard"
    GET_COSTS = "get_costs"
    GET_DEPARTMENTS = "get_departments"
    GET_RECOMMENDATIONS = "get_recommendations"
    SIMULATE = "simulate"
    APPLY_SAVINGS = "apply_savings"
    INCREASE_LIMIT = "increase_limit"
    GET_VAULT_BALANCE = "get_vault_balance"
    TRANSFER = "transfer"
    FREEZE = "freeze"
    UNKNOWN = "unknown"


class VoiceCommand(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="es", min_length=2, max_length=20)
    year: int = Field(default=2026, ge=2000, le=2100)
    month: int = Field(default=11, ge=1, le=12)
    synthesize_audio: bool = False


class VoiceResponse(BaseModel):
    intent: VoiceIntent
    message: str = Field(min_length=1)
    data: dict[str, Any] | None = None
    audio_url: str | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    requires_confirmation: bool


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class SpeechResponse(BaseModel):
    audio_base64: str
    audio_mime_type: str = "audio/mpeg"


class PriceOracleRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=80)
    service: str = Field(min_length=2, max_length=120)
    region: str | None = Field(default=None, max_length=80)


class PriceOracleResponse(BaseModel):
    provider: str
    service: str
    region: str | None = None
    prices: list[dict[str, Any]]
    sources: list[str]
    retrieved_at: str
