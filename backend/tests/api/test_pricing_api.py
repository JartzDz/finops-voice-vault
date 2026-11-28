import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints.pricing import router
from app.services.ai import firecrawl


REQUEST = {"provider": "AWS", "service": "S3", "region": "us-east-1"}
AWS_PAGE = "https://aws.amazon.com/s3/pricing/"
OTHER_PAGE = "https://example.test/storage-rates"
THIRD_PAGE = "https://another.example.test/storage-rates"
PRICE = {"item": "Fixture storage", "price": 0.123, "currency": "USD", "unit": "GB-month"}
FIXTURE_KEY = "fixture-firecrawl-credential"


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    with TestClient(app) as api:
        yield api


@pytest.fixture
def mock_firecrawl(monkeypatch):
    def configure(*replies):
        calls = []
        pending = iter(replies)

        def post(url, *, headers, json, timeout):
            calls.append((url, json))
            assert headers == {"Authorization": f"Bearer {FIXTURE_KEY}"}
            assert timeout > 0
            reply = next(pending)
            if isinstance(reply, Exception):
                raise reply
            status, payload = reply
            request = httpx.Request("POST", url)
            if isinstance(payload, bytes):
                return httpx.Response(status, content=payload, request=request)
            return httpx.Response(status, json=payload, request=request)

        monkeypatch.setattr(firecrawl.settings, "FIRECRAWL_API_KEY", FIXTURE_KEY)
        monkeypatch.setattr(firecrawl.httpx, "post", post)
        return calls

    return configure


def search_result(*urls):
    return {"success": True, "data": {"web": [{"url": url} for url in urls]}}


def scrape_result(*prices):
    return {"success": True, "data": {"json": {"prices": list(prices)}}}


def test_reads_firecrawl_v2_web_results_and_scrapes_valid_sources(client, mock_firecrawl):
    search = search_result(OTHER_PAGE, AWS_PAGE, AWS_PAGE, "ftp://example.test/prices", None)
    search["data"]["web"].append("invalid entry")
    search["data"]["news"] = [{"url": "https://news.example.test"}]
    calls = mock_firecrawl(
        (200, search),
        (200, scrape_result(PRICE)),
        (200, scrape_result()),
    )

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 200
    result = response.json()
    assert result["prices"] == [PRICE]
    assert result["sources"] == [AWS_PAGE, OTHER_PAGE]
    assert {key: result[key] for key in REQUEST} == REQUEST
    assert calls[0] == (
        f"{firecrawl.FIRECRAWL_API}/search",
        {"query": "AWS S3 official pricing us-east-1", "limit": 5, "sources": ["web"]},
    )
    assert [body["url"] for _, body in calls[1:]] == [AWS_PAGE, OTHER_PAGE]
    assert all(url == f"{firecrawl.FIRECRAWL_API}/scrape" for url, _ in calls[1:])
    format_options = calls[1][1]["formats"][0]
    assert format_options["type"] == "json"
    assert format_options["schema"] == firecrawl.PRICE_SCHEMA
    assert "us-east-1" in format_options["prompt"]


@pytest.mark.parametrize(
    "payload",
    [
        b"not json",
        [1, 2],
        {"success": False, "data": {"web": [{"url": AWS_PAGE}]}},
        {"success": True, "data": [{"url": AWS_PAGE}]},
        {"success": True, "data": {}},
        {"success": True, "data": {"web": "not a list"}},
        search_result(),
        search_result(None, "not a URL"),
    ],
)
def test_rejects_invalid_search_response_without_scraping(client, mock_firecrawl, caplog, payload):
    calls = mock_firecrawl((200, payload))

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 502
    assert response.json() == {"detail": "Pricing provider unavailable"}
    assert len(calls) == 1
    assert "Firecrawl search failed" in caplog.text


def test_keeps_valid_prices_when_other_pages_fail(client, mock_firecrawl, caplog):
    calls = mock_firecrawl(
        (200, search_result(AWS_PAGE, OTHER_PAGE, THIRD_PAGE)),
        (429, {"error": f"upstream body containing {FIXTURE_KEY}"}),
        (200, {"success": True, "data": {"json": {"prices": {"unexpected": True}}}}),
        (200, scrape_result({**PRICE, "price": "invalid"}, PRICE, {**PRICE, "price": True})),
    )

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 200
    assert response.json()["prices"] == [PRICE]
    assert response.json()["sources"] == [THIRD_PAGE]
    assert len(calls) == 4
    assert "source_index=1, upstream_status=429" in caplog.text
    assert "source_index=2" in caplog.text
    assert "ignored 2 invalid price rows" in caplog.text
    assert FIXTURE_KEY not in caplog.text
    assert "upstream body" not in caplog.text


def test_all_scrapes_failing_returns_controlled_error(client, mock_firecrawl, caplog):
    mock_firecrawl(
        (200, search_result(AWS_PAGE, OTHER_PAGE)),
        httpx.ReadTimeout(f"private error context: {FIXTURE_KEY}"),
        (200, scrape_result({"item": "missing required fields"})),
    )

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 502
    assert response.json() == {"detail": "Pricing provider unavailable"}
    assert "reason=ReadTimeout" in caplog.text
    assert "data.json.prices contains no valid price rows" in caplog.text
    assert FIXTURE_KEY not in caplog.text
    assert "private error context" not in caplog.text


def test_tries_a_lower_ranked_source_after_the_first_three_fail(client, mock_firecrawl):
    fallback = "https://fallback.example.test/storage-rates"
    calls = mock_firecrawl(
        (200, search_result(AWS_PAGE, OTHER_PAGE, THIRD_PAGE, fallback)),
        (504, {"error": "timeout"}),
        (502, {"error": "upstream unavailable"}),
        (200, {"success": True, "data": {"json": None}}),
        (200, scrape_result(PRICE)),
    )

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 200
    assert response.json()["sources"] == [fallback]
    assert response.json()["prices"] == [PRICE]
    assert len(calls) == 5


def test_keeps_partial_results_when_time_budget_is_exhausted(client, mock_firecrawl, monkeypatch, caplog):
    clock = iter((0.0, 0.0, 226.0))
    monkeypatch.setattr(firecrawl, "monotonic", lambda: next(clock))
    calls = mock_firecrawl(
        (200, search_result(AWS_PAGE, OTHER_PAGE)),
        (200, scrape_result(PRICE)),
    )

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 200
    assert response.json()["sources"] == [AWS_PAGE]
    assert response.json()["prices"] == [PRICE]
    assert len(calls) == 2
    assert "pricing request ran out of time" in caplog.text


def test_valid_empty_extraction_keeps_the_public_source(client, mock_firecrawl):
    mock_firecrawl((200, search_result(AWS_PAGE)), (200, scrape_result()))

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 200
    assert response.json()["prices"] == []
    assert response.json()["sources"] == [AWS_PAGE]


def test_missing_api_key_never_calls_firecrawl(client, mock_firecrawl, monkeypatch):
    calls = mock_firecrawl()
    monkeypatch.setattr(firecrawl.settings, "FIRECRAWL_API_KEY", "")

    response = client.post("/api/v1/pricing/oracle", json=REQUEST)

    assert response.status_code == 503
    assert response.json() == {"detail": "Pricing oracle is not configured"}
    assert calls == []
