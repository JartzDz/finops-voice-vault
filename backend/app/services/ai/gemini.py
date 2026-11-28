import json
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.voice import VoiceIntent
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError


class GeminiService:
    """Classifies voice commands and drafts answers grounded in FinOps data."""

    def analyze(self, text: str, context: dict[str, Any]) -> dict[str, Any]:
        if not settings.GEMINI_API_KEY:
            raise ProviderNotConfigured("Gemini is not configured")

        allowed_intents = [intent.value for intent in VoiceIntent]
        prompt = (
            "Eres el asistente FinOps Voice Vault. Interpreta la solicitud en español o inglés. "
            "Responde ÚNICAMENTE con JSON que tenga intent, message, action_data. "
            f"intent debe ser uno de: {', '.join(allowed_intents)}. "
            "Usa el contexto proporcionado para responder preguntas de gastos. No inventes cifras. "
            "Para transfer, apply_savings, increase_limit o freeze clasifica la intención pero no afirmes haber ejecutado "
            "ninguna operación. Si no hay contexto suficiente, dilo claramente.\n"
            f"CONTEXTO JSON: {json.dumps(context, ensure_ascii=False, default=str)}\n"
            f"SOLICITUD: {text}"
        )
        schema = {
            "type": "OBJECT",
            "properties": {
                "intent": {"type": "STRING", "enum": allowed_intents},
                "message": {"type": "STRING"},
                "action_data": {"type": "OBJECT"},
            },
            "required": ["intent", "message", "action_data"],
            "propertyOrdering": ["intent", "message", "action_data"],
        }
        try:
            response = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent",
                headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
                },
                timeout=45.0,
            )
            response.raise_for_status()
            body = response.json()
            raw = body["candidates"][0]["content"]["parts"][0]["text"]
            result = json.loads(raw)
            if result.get("intent") not in allowed_intents or not isinstance(result.get("message"), str):
                raise ValueError("Invalid Gemini response schema")
            if not isinstance(result.get("action_data"), dict):
                result["action_data"] = {}
            return result
        except (httpx.HTTPError, AttributeError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderRequestError("Gemini request failed or returned invalid JSON") from exc
