
import logging

import httpx
from postgrest.exceptions import APIError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.database import SupabaseNotConfigured
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.router import api_router
from app.services.solana.client import VaultError


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Intelligent multi-cloud FinOps platform "
        "with voice assistance and blockchain vault."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)


logger = logging.getLogger(__name__)


@app.exception_handler(VaultError)
async def vault_error(request: Request, exc: VaultError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(SupabaseNotConfigured)
async def configuration_error(request: Request, exc: SupabaseNotConfigured):
    logger.error("Supabase is not configured")
    return JSONResponse(status_code=503, content={"detail": "Data service unavailable"})


@app.exception_handler(httpx.HTTPError)
@app.exception_handler(APIError)
async def data_service_error(request: Request, exc: Exception):
    # Do not log upstream response bodies or credentials.
    logger.error("Data service request failed (%s)", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "Data service unavailable"})


# Configuración CORS para el frontend local.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/", tags=["System"])
def root():
    return {
        "name": settings.APP_NAME,
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "environment": settings.APP_ENV
    }


app.include_router(
    api_router,
    prefix="/api/v1"
)
