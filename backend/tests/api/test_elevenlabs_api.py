import base64
import logging

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints.voice import router
from app.services.ai import elevenlabs


API_KEY = "a1" * 16
VOICE_ID = "fixture-voice-id"
TEXT = "Private fixture text"
REQUEST_ID = "3c807fc4c3a1705f9638ecc764a91c01"
HEADER_VALUE = "private fixture header value"
PROVIDER_MESSAGE = "private fixture provider message"
PUBLIC_FAILURE = {"detail": "Speech provider unavailable"}
PATH = "/api/v1/voice/synthesize"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(elevenlabs.settings, "ELEVENLABS_API_KEY", API_KEY)
    monkeypatch.setattr(elevenlabs.settings, "ELEVENLABS_VOICE_ID", VOICE_ID)
    monkeypatch.setattr(elevenlabs.settings, "ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    with TestClient(app) as api:
        yield api


def mock_response(monkeypatch, status, *, response_headers=None, **body):
    def post(url, *, params, headers, json, timeout):
        assert url == f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}"
        assert params == {"output_format": "mp3_44100_128"}
        assert headers == {"xi-api-key": API_KEY}
        assert json["model_id"] == "eleven_multilingual_v2"
        assert timeout == 45.0
        upstream_request = httpx.Request("POST", url, params=params, headers=headers, json=json)
        return httpx.Response(status, headers=response_headers, request=upstream_request, **body)

    monkeypatch.setattr(elevenlabs.httpx, "post", post)


def diagnostic_record(caplog):
    records = [record for record in caplog.records if record.name == elevenlabs.__name__]
    assert len(records) == 1
    assert records[0].levelno == logging.WARNING
    assert records[0].exc_info is None
    return records[0].getMessage()


@pytest.mark.parametrize(
    ("status", "detail", "code", "category"),
    [
        (401, {"code": "invalid_api_key"}, "invalid_api_key", "authentication"),
        (
            403, {"code": "insufficient_permissions", "status": "invalid_api_key"},
            "insufficient_permissions", "permissions",
        ),
        (402, {"code": "insufficient_credits"}, "insufficient_credits", "credits"),
        (401, {"status": "quota_exceeded"}, "quota_exceeded", "credits"),
        (404, {"code": "voice_not_found"}, "voice_not_found", "voice"),
        (403, {"code": "voice_access_denied"}, "voice_access_denied", "voice"),
        (404, {"code": "model_not_found"}, "model_not_found", "model"),
        (403, {"code": "model_access_denied"}, "model_access_denied", "model"),
        (400, {"code": "invalid_parameters", "param": "model_id"}, "invalid_parameters", "model"),
        (422, {"code": "invalid_parameters", "param": "voice_id"}, "invalid_parameters", "voice"),
        (429, {"status": "too_many_concurrent_requests"}, "too_many_concurrent_requests", "rate_limit"),
    ],
)
def test_logs_exact_provider_status_code_and_category(
    client, monkeypatch, caplog, status, detail, code, category
):
    mock_response(
        monkeypatch,
        status,
        response_headers={"x-arbitrary-header": HEADER_VALUE},
        json={"detail": {
            **detail,
            "request_id": REQUEST_ID,
            "message": f"{PROVIDER_MESSAGE} {API_KEY} {TEXT}",
        }},
    )

    response = client.post(PATH, json={"text": TEXT})

    assert response.status_code == 502
    assert response.json() == PUBLIC_FAILURE
    message = diagnostic_record(caplog)
    assert f"upstream_status={status}," in message
    assert f"provider_code={code}," in message
    assert f"request_id={REQUEST_ID}," in message
    assert f"category={category})" in message
    for private_value in (API_KEY, TEXT, HEADER_VALUE, PROVIDER_MESSAGE, VOICE_ID, "xi-api-key"):
        assert private_value not in caplog.text
        assert private_value not in response.text


def test_non_json_response_still_logs_status_and_correlation_id(client, monkeypatch, caplog):
    mock_response(
        monkeypatch,
        503,
        response_headers={"request-id": "req_fixture-503", "set-cookie": HEADER_VALUE},
        content=f"<html>{PROVIDER_MESSAGE}</html>".encode(),
    )

    response = client.post(PATH, json={"text": TEXT})

    assert response.status_code == 502
    assert response.json() == PUBLIC_FAILURE
    message = diagnostic_record(caplog)
    assert "upstream_status=503, provider_code=None, request_id=req_fixture-503, category=provider" in message
    assert HEADER_VALUE not in caplog.text
    assert PROVIDER_MESSAGE not in caplog.text


@pytest.mark.parametrize(
    "code, request_id, text",
    [
        (API_KEY, API_KEY, TEXT),
        ("unrecognized_provider_code", "req_echo_private_input", "echo_private_input"),
        (["invalid_api_key"], "request-id\nforged line", TEXT),
    ],
)
def test_unsafe_provider_metadata_is_discarded(client, monkeypatch, caplog, code, request_id, text):
    mock_response(
        monkeypatch,
        403,
        json={"detail": {"code": code, "status": {"not": "a string"}, "request_id": request_id}},
    )

    response = client.post(PATH, json={"text": text})

    assert response.status_code == 502
    assert response.json() == PUBLIC_FAILURE
    assert "upstream_status=403, provider_code=None, request_id=None, category=permissions" in diagnostic_record(caplog)
    assert request_id not in caplog.text
    assert API_KEY not in caplog.text
    assert text not in caplog.text


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadTimeout])
def test_logs_transport_type_without_exception_message(client, monkeypatch, caplog, error_type):
    def post(*args, **kwargs):
        raise error_type(f"{PROVIDER_MESSAGE} {API_KEY} {TEXT}")

    monkeypatch.setattr(elevenlabs.httpx, "post", post)

    response = client.post(PATH, json={"text": TEXT})

    assert response.status_code == 502
    assert response.json() == PUBLIC_FAILURE
    message = diagnostic_record(caplog)
    assert f"category=connection, transport_error={error_type.__name__}" in message
    assert "upstream_status" not in message
    for private_value in (API_KEY, TEXT, PROVIDER_MESSAGE):
        assert private_value not in caplog.text
        assert private_value not in response.text


def test_success_preserves_base64_audio_and_mime_type(client, monkeypatch, caplog):
    audio = b"ID3 fixture"
    mock_response(monkeypatch, 200, response_headers={"content-type": "audio/mpeg; charset=binary"}, content=audio)

    response = client.post(PATH, json={"text": TEXT})

    assert response.status_code == 200
    assert response.json() == {
        "audio_base64": base64.b64encode(audio).decode("ascii"),
        "audio_mime_type": "audio/mpeg",
    }
    assert all(record.name != elevenlabs.__name__ for record in caplog.records)


def test_missing_key_remains_a_configuration_error(client, monkeypatch):
    monkeypatch.setattr(elevenlabs.settings, "ELEVENLABS_API_KEY", "")

    def post(*args, **kwargs):
        pytest.fail("ElevenLabs must not be called without credentials")

    monkeypatch.setattr(elevenlabs.httpx, "post", post)

    response = client.post(PATH, json={"text": TEXT})

    assert response.status_code == 503
    assert response.json() == {"detail": "Speech synthesis is not configured"}
