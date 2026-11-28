
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.router import api_router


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


# Configuración CORS para el frontend local.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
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
