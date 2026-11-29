import base64
import logging
import re
from typing import Any

import httpx

from app.core.config import settings
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError


logger = logging.getLogger(__name__)

# Only recognized provider codes may reach the logs.
_CODE_CATEGORIES = {
    "authentication_error": "authentication",
    "invalid_api_key": "authentication",
    "invalid_authorization_header": "authentication",
    "missing_api_key": "authentication",
    "unauthorized": "authentication",
    "authorization_error": "permissions",
    "forbidden": "permissions",
    "insufficient_permissions": "permissions",
    "missing_permissions": "permissions",
    "workspace_access_denied": "permissions",
    "feature_not_available": "permissions",
    "subscription_required": "permissions",
    "payment_required": "credits",
    "insufficient_credits": "credits",
    "quota_exceeded": "credits",
    "invalid_voice_id": "voice",
    "voice_not_found": "voice",
    "voice_access_denied": "voice",
    "invalid_model_id": "model",
    "model_not_found": "model",
    "model_access_denied": "model",
    "unsupported_model": "model",
    "not_found": "not_found",
    "bad_request": "validation",
    "invalid_request": "validation",
    "invalid_parameters": "validation",
    "validation_error": "validation",
    "missing_required_field": "validation",
    "invalid_output_format": "validation",
    "max_character_limit_exceeded": "validation",
    "text_too_long": "validation",
    "concurrent_limit_exceeded": "rate_limit",
    "rate_limit_exceeded": "rate_limit",
    "system_busy": "rate_limit",
    "too_many_concurrent_requests": "rate_limit",
    "internal_error": "provider",
    "service_unavailable": "provider",
    "maintenance": "provider",
}
_STATUS_CATEGORIES = {
    400: "validation",
    401: "authentication",
    402: "credits",
    403: "permissions",
    404: "not_found",
    422: "validation",
    429: "rate_limit",
}
_PARAMETER_CATEGORIES = {"model_id": "model", "voice_id": "voice"}
_REQUEST_ID = re.compile(
    r"(?:[a-fA-F0-9]{32}|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"
    r"|req(?:uest)?[-_][a-zA-Z0-9_-]{1,80})"
)


def _error_detail(response: httpx.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError:
        return {}
    detail = payload.get("detail") if isinstance(payload, dict) else None
    return detail if isinstance(detail, dict) else {}


def _request_id(response: httpx.Response, detail: dict[str, Any], text: str) -> str | None:
    key = settings.ELEVENLABS_API_KEY.strip()
    text = text.strip()
    for value in (detail.get("request_id"), response.headers.get("request-id")):
        if not isinstance(value, str) or not _REQUEST_ID.fullmatch(value):
            continue
        if (key and key in value) or value == text or (len(text) >= 8 and text in value):
            continue
        return value
    return None


def _log_http_failure(response: httpx.Response, text: str) -> None:
    detail = _error_detail(response)
    code = next(
        (
            value
            for value in (detail.get("code"), detail.get("status"))
            if isinstance(value, str) and value in _CODE_CATEGORIES
        ),
        None,
    )
    category = _CODE_CATEGORIES.get(code) or _STATUS_CATEGORIES.get(response.status_code, "provider")
    param = detail.get("param")
    if category == "validation" and isinstance(param, str):
        category = _PARAMETER_CATEGORIES.get(param, category)

    logger.warning(
        "ElevenLabs synthesis failed (upstream_status=%s, provider_code=%s, request_id=%s, category=%s)",
        response.status_code,
        code,
        _request_id(response, detail, text),
        category,
    )


class ElevenLabsService:
    """Synchronous text-to-speech adapter returning browser-ready audio bytes."""

    def synthesize(self, text: str) -> tuple[str, str]:
        if not settings.ELEVENLABS_API_KEY or not settings.ELEVENLABS_VOICE_ID:
            raise ProviderNotConfigured("ElevenLabs is not configured")

        try:
            response = httpx.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{settings.ELEVENLABS_VOICE_ID}",
                params={"output_format": "mp3_44100_128"},
                headers={"xi-api-key": settings.ELEVENLABS_API_KEY},
                json={"text": text, "model_id": settings.ELEVENLABS_MODEL_ID},
                timeout=45.0,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            _log_http_failure(exc.response, text)
            raise ProviderRequestError("ElevenLabs request failed") from exc
        except httpx.HTTPError as exc:
            logger.warning("ElevenLabs synthesis failed (category=connection, transport_error=%s)", type(exc).__name__)
            raise ProviderRequestError("ElevenLabs request failed") from exc

        mime_type = response.headers.get("content-type", "audio/mpeg").split(";", 1)[0]
        return base64.b64encode(response.content).decode("ascii"), mime_type
