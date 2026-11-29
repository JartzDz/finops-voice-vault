from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.schemas.voice import (
    SpeechRequest,
    SpeechResponse,
    VoiceCommand,
    VoiceIntent,
    VoiceResponse,
)
from app.services.ai.elevenlabs import ElevenLabsService
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError
from app.services.ai.gemini import GeminiService
from app.services.finops.engine import FinOpsEngine
from app.services.finops.queries import FinOpsQueries

router = APIRouter(prefix="/voice", tags=["Voice"])


@router.post("/command", response_model=VoiceResponse)
def command(request: VoiceCommand):
    try:
        period_start = datetime(request.year, request.month, 1, tzinfo=timezone.utc)
        analysis = FinOpsEngine().analyze(period_start)
        queries = FinOpsQueries()
        departments = queries.get_departments(period_start)
        costs = queries.get_costs(period_start)
        department_names = {
            str(department.id): department.name
            for department in departments.departments
        }
        context = {
            "summary": analysis.summary.model_dump(mode="json"),
            "departments": [
                department.model_dump(mode="json")
                for department in departments.departments
            ],
            "costs": {
                "total_records": costs.total_records,
                "total_cost": str(costs.total_cost),
                "records": [
                    {
                        "department_id": str(record.department_id),
                        "department_name": department_names.get(str(record.department_id)),
                        "provider_name": record.provider_name,
                        "service_name": record.service_name,
                        "service_category": record.service_category,
                        "resource_id": record.resource_id,
                        "resource_name": record.resource_name,
                        "region_id": record.region_id,
                        "effective_cost": str(record.effective_cost),
                    }
                    for record in costs.records
                ],
            },
            "recommendations": [item.model_dump(mode="json") for item in analysis.recommendations],
            "currency": "USD",
            "disclaimer": "Ahorros estimados, no ejecutados.",
        }
        result = GeminiService().analyze(request.text, context, language=request.language)
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Voice AI is not configured") from exc
    except ProviderRequestError as exc:
        raise HTTPException(status_code=502, detail="Voice AI provider unavailable") from exc

    try:
        intent = VoiceIntent(result["intent"])
    except ValueError:
        intent = VoiceIntent.UNKNOWN

    # Mutating wallet actions always require a separate confirmation/authorization flow.
    requires_confirmation = intent in {
        VoiceIntent.TRANSFER,
        VoiceIntent.APPLY_SAVINGS,
        VoiceIntent.INCREASE_LIMIT,
        VoiceIntent.FREEZE,
    }
    audio_base64 = None
    audio_mime_type = None
    if request.synthesize_audio:
        try:
            audio_base64, audio_mime_type = ElevenLabsService().synthesize(result["message"])
        except ProviderNotConfigured as exc:
            raise HTTPException(status_code=503, detail="Speech synthesis is not configured") from exc
        except ProviderRequestError as exc:
            raise HTTPException(status_code=502, detail="Speech provider unavailable") from exc

    return VoiceResponse(
        intent=intent,
        message=result["message"],
        data=result.get("action_data") or None,
        requires_confirmation=requires_confirmation,
        audio_base64=audio_base64,
        audio_mime_type=audio_mime_type,
    )


@router.post("/synthesize", response_model=SpeechResponse)
def synthesize(request: SpeechRequest):
    try:
        audio_base64, mime_type = ElevenLabsService().synthesize(request.text)
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Speech synthesis is not configured") from exc
    except ProviderRequestError as exc:
        raise HTTPException(status_code=502, detail="Speech provider unavailable") from exc
    return SpeechResponse(audio_base64=audio_base64, audio_mime_type=mime_type)
