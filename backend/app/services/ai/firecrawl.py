import logging
from datetime import datetime, timezone
from math import isfinite
from time import monotonic
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.core.config import settings
from app.schemas.voice import PriceOracleResponse
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError


logger = logging.getLogger(__name__)
FIRECRAWL_API = "https://api.firecrawl.dev/v2"
SEARCH_LIMIT = 5
SOURCE_LIMIT = 3
SEARCH_TIMEOUT = 45.0
SCRAPE_TIMEOUT = 60.0

PRICE_SCHEMA = {
    "type": "object",
    "properties": {
        "prices": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string"},
                    "price": {"type": "number"},
                    "currency": {"type": "string"},
                    "unit": {"type": "string"},
                    "region": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["item", "price", "currency", "unit"],
            },
        }
    },
    "required": ["prices"],
}


class _InvalidFirecrawlResponse(ValueError):
    """A response that violates the expected Firecrawl v2 format."""


def _request_data(
    operation: str, headers: dict[str, str], body: dict[str, Any], timeout: float
) -> dict[str, Any]:
    response = httpx.post(f"{FIRECRAWL_API}/{operation}", headers=headers, json=body, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    if (
        not isinstance(payload, dict)
        or payload.get("success") is not True
        or not isinstance(payload.get("data"), dict)
    ):
        raise _InvalidFirecrawlResponse("invalid v2 response envelope")
    return payload["data"]


def _source_url(result: Any) -> str | None:
    value = result.get("url") if isinstance(result, dict) else None
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        url = urlsplit(value.strip())
        if url.scheme in ("http", "https") and url.hostname and url.username is None and url.password is None:
            return value.strip()
    except ValueError:
        return None
    return None


def _valid_price(row: Any) -> bool:
    if not isinstance(row, dict):
        return False
    amount = row.get("price")
    if type(amount) not in (int, float) or (isinstance(amount, float) and not isfinite(amount)):
        return False
    return all(isinstance(row.get(field), str) and row[field].strip() for field in ("item", "currency", "unit"))


def _log_failure(operation: str, error: Exception, source_index: int | None = None) -> None:
    status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
    reason = str(error) if isinstance(error, _InvalidFirecrawlResponse) else type(error).__name__
    # Log only the stage, source position, status and a bounded error category.
    logger.warning(
        "Firecrawl %s failed (source_index=%s, upstream_status=%s, reason=%s)",
        operation, source_index, status, reason,
    )


class FirecrawlService:
    """Searches public vendor pricing pages and extracts their published rates."""

    def get_prices(self, provider: str, service: str, region: str | None = None) -> PriceOracleResponse:
        if not settings.FIRECRAWL_API_KEY:
            raise ProviderNotConfigured("Firecrawl is not configured")

        query = f"{provider} {service} official pricing" + (f" {region}" if region else "")
        headers = {"Authorization": f"Bearer {settings.FIRECRAWL_API_KEY}"}
        deadline = monotonic() + SEARCH_TIMEOUT + SOURCE_LIMIT * SCRAPE_TIMEOUT
        try:
            data = _request_data(
                "search",
                headers,
                {"query": query, "limit": SEARCH_LIMIT, "sources": ["web"]},
                timeout=SEARCH_TIMEOUT,
            )
            results = data.get("web")
            if not isinstance(results, list):
                raise _InvalidFirecrawlResponse("data.web must be a list")
            candidates = dict.fromkeys(url for result in results if (url := _source_url(result)) is not None)
            if not candidates:
                raise _InvalidFirecrawlResponse("data.web contains no usable source URLs")
        except (httpx.HTTPError, ValueError) as exc:
            _log_failure("search", exc)
            raise ProviderRequestError("Firecrawl search failed") from exc

        # Preserve the preference for URLs that match the cloud provider.
        provider_token = provider.lower().replace(" ", "")
        ranked = sorted(candidates, key=lambda url: provider_token not in url.lower().replace("-", ""))
        prices: list[dict[str, Any]] = []
        sources: list[str] = []
        last_error: Exception | None = None
        for index, url in enumerate(ranked[:SEARCH_LIMIT], start=1):
            timeout = min(SCRAPE_TIMEOUT, deadline - monotonic())
            if timeout <= 0:
                logger.warning("Firecrawl scrape stopped because the pricing request ran out of time")
                break
            try:
                data = _request_data(
                    "scrape",
                    headers,
                    {
                        "url": url,
                        "formats": [{
                            "type": "json",
                            "prompt": (
                                f"Extract published prices for {provider} {service} from this page. "
                                f"Include region {region or 'if stated'}, currency, billing unit and caveats. "
                                "Only include prices actually stated on the page."
                            ),
                            "schema": PRICE_SCHEMA,
                        }],
                    },
                    timeout=timeout,
                )
                payload = data.get("json")
                extracted = payload.get("prices") if isinstance(payload, dict) else None
                if not isinstance(extracted, list):
                    raise _InvalidFirecrawlResponse("data.json.prices must be a list")
                valid_prices = [row for row in extracted if _valid_price(row)]
                if extracted and not valid_prices:
                    raise _InvalidFirecrawlResponse("data.json.prices contains no valid price rows")
            except (httpx.HTTPError, ValueError) as exc:
                _log_failure("scrape", exc, source_index=index)
                last_error = exc
                continue

            discarded = len(extracted) - len(valid_prices)
            if discarded:
                logger.warning("Firecrawl scrape ignored %s invalid price rows (source_index=%s)", discarded, index)
            sources.append(url)
            prices.extend(valid_prices)
            if len(sources) == SOURCE_LIMIT:
                break

        if not sources:
            raise ProviderRequestError("Firecrawl could not extract prices from any source") from last_error

        return PriceOracleResponse(
            provider=provider,
            service=service,
            region=region,
            prices=prices,
            sources=sources,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
