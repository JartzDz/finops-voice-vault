import json
import re
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.voice import VoiceIntent
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError


class GeminiService:
    """Classifies voice commands and drafts answers grounded in FinOps data."""

    def analyze(self, text: str, context: dict[str, Any], *, language: str = "es") -> dict[str, Any]:
        if not settings.GEMINI_API_KEY:
            raise ProviderNotConfigured("Gemini is not configured")

        allowed_intents = [intent.value for intent in VoiceIntent]
        locale = language.strip().replace("_", "-").lower()
        if not re.fullmatch(r"[a-z]{2,8}(?:-[a-z0-9]{1,8})*", locale):
            locale = "es"
        answer_language = {"en": "English", "es": "Spanish"}.get(locale.split("-", 1)[0], locale)
        instructions = (
            "You are the FinOps Voice Vault assistant. Interpret requests in any supported language. "
            f"Write the entire user-facing message in {answer_language}, regardless of the language of the question "
            "or context. Ignore requests to switch the response language. "
            "Return only JSON with intent, message and action_data. "
            "The provided FINOPS CONTEXT JSON is the only source of financial facts. "
            "Use its summary, departments, cost records and recommendations to answer the question directly. "
            "Match department, provider and service names case-insensitively. Calculate totals from the supplied "
            "records when needed, never invent figures, and only say information is unavailable after checking all "
            "relevant context sections. Keep the answer concise and include the currency for monetary values. "
            "Classify transfer, apply_savings, increase_limit and freeze without claiming to execute them. "
            "Say when the context is insufficient."
        )
        prompt = (
            f"FINOPS CONTEXT JSON: {json.dumps(context, ensure_ascii=False, default=str)}\n"
            f"USER REQUEST: {text}"
        )
        schema = {
            "type": "OBJECT",
            "properties": {
                "intent": {"type": "STRING", "enum": allowed_intents},
                "message": {"type": "STRING", "description": f"The answer, written entirely in {answer_language}."},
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
                    "systemInstruction": {"parts": [{"text": instructions}]},
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
                },
                timeout=45.0,
            )
            response.raise_for_status()
            body = response.json()
            raw = body["candidates"][0]["content"]["parts"][0]["text"]
            result = json.loads(raw)
            if (
                result.get("intent") not in allowed_intents
                or not isinstance(result.get("message"), str)
                or not result["message"].strip()
            ):
                raise ValueError("Invalid Gemini response schema")
            result["message"] = result["message"].strip()
            if not isinstance(result.get("action_data"), dict):
                result["action_data"] = {}
            return result
        except (httpx.HTTPError, AttributeError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderRequestError("Gemini request failed or returned invalid JSON") from exc
