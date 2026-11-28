from fastapi import APIRouter, HTTPException

from app.schemas.voice import VoiceCommand, VoiceResponse

router = APIRouter(prefix="/voice", tags=["Voice"])


@router.post("/command", response_model=VoiceResponse, responses={501: {"description": "Voice integration not implemented"}})
def command(request: VoiceCommand):
    raise HTTPException(status_code=501, detail="Voice integration not implemented")
