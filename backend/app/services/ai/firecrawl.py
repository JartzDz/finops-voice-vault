from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.voice import PriceOracleResponse
from app.services.ai.errors import ProviderNotConfigured, ProviderRequestError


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


class FirecrawlService:
    """Searches public vendor pricing pages and extracts their published rates."""

    def get_prices(self, provider: str, service: str, region: str | None = None) -> PriceOracleResponse:
        if not settings.FIRECRAWL_API_KEY:
            raise ProviderNotConfigured("Firecrawl is not configured")

        query = f"{provider} {service} official pricing" + (f" {region}" if region else "")
        headers = {"Authorization": f"Bearer {settings.FIRECRAWL_API_KEY}"}
        try:
            search = httpx.post(
                "https://api.firecrawl.dev/v2/search",
                headers=headers,
                json={"query": query, "limit": 5, "sources": ["web"]},
                timeout=45.0,
            )
            search.raise_for_status()
            results = search.json().get("data", [])
            if not isinstance(results, list):
                raise ValueError("Invalid Firecrawl search response")
            official = [item for item in results if isinstance(item, dict) and item.get("url")]
            if not official:
                raise ProviderRequestError("No public pricing source found")

            # Prefer official provider pages when the search results include one.
            provider_token = provider.lower().replace(" ", "")
            ranked = sorted(
                official,
                key=lambda item: 0 if provider_token in str(item["url"]).lower().replace("-", "") else 1,
            )
            source_urls = [str(item["url"]) for item in ranked[:3]]
            prices: list[dict[str, Any]] = []
            for url in source_urls:
                scraped = httpx.post(
                    "https://api.firecrawl.dev/v2/scrape",
                    headers=headers,
                    json={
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
                    timeout=60.0,
                )
                scraped.raise_for_status()
                payload = scraped.json().get("data", {}).get("json", {})
                extracted = payload.get("prices", []) if isinstance(payload, dict) else []
                if isinstance(extracted, list):
                    prices.extend(item for item in extracted if isinstance(item, dict))

        except ProviderRequestError:
            raise
        except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError) as exc:
            raise ProviderRequestError("Firecrawl request failed or returned invalid data") from exc

        return PriceOracleResponse(
            provider=provider,
            service=service,
            region=region,
            prices=prices,
            sources=source_urls,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
