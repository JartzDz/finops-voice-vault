
from fastapi import APIRouter

from app.api.v1.endpoints import finops


api_router = APIRouter()


api_router.include_router(
    finops.router,
    tags=["FinOps"]
)
