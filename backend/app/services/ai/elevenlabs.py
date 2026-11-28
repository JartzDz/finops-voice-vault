import base64

import httpx

from app.core.config import settings
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError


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
        except httpx.HTTPError as exc:
            raise ProviderRequestError("ElevenLabs request failed") from exc

        mime_type = response.headers.get("content-type", "audio/mpeg").split(";", 1)[0]
        return base64.b64encode(response.content).decode("ascii"), mime_type
