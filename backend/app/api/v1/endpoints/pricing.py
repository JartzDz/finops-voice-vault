from fastapi import APIRouter, HTTPException

from app.schemas.voice import PriceOracleRequest, PriceOracleResponse
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError
from app.services.ai.firecrawl import FirecrawlService

router = APIRouter(prefix="/pricing", tags=["Pricing"])


@router.post("/oracle", response_model=PriceOracleResponse)
def pricing_oracle(request: PriceOracleRequest):
    try:
        return FirecrawlService().get_prices(request.provider, request.service, request.region)
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Pricing oracle is not configured") from exc
    except ProviderRequestError as exc:
        raise HTTPException(status_code=502, detail="Pricing provider unavailable") from exc
