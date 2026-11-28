
from fastapi import APIRouter

from app.api.v1.endpoints import finops, pricing


api_router = APIRouter()


api_router.include_router(
    finops.router,
    tags=["FinOps"]
)
api_router.include_router(pricing.router)

from app.api.v1.endpoints import vault, voice

api_router.include_router(voice.router)
api_router.include_router(vault.router)
