import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import voice
from app.services.ai import gemini


@pytest.mark.parametrize(
    ("language", "answer_language", "message"),
    [
        ("en", "English", "Total costs were $100."),
        ("en-US", "English", "Total costs were $100."),
        (None, "Spanish", "El gasto total fue de $100."),
        ("es", "Spanish", "El gasto total fue de $100."),
    ],
)
def test_voice_command_tells_gemini_to_use_requested_language(monkeypatch, language, answer_language, message):
    question = "¿Cuál fue el gasto total? Responde en el idioma de la pregunta."
    analysis = SimpleNamespace(
        summary=SimpleNamespace(model_dump=lambda **_: {"total_cost": "100.00"}),
        recommendations=[],
    )
    monkeypatch.setattr(voice, "FinOpsEngine", lambda: SimpleNamespace(analyze=lambda _: analysis))
    monkeypatch.setattr(gemini.settings, "GEMINI_API_KEY", "fixture-key")

    def generate(url, *, headers, json: dict, timeout):
        instruction = json["systemInstruction"]["parts"][0]["text"]
        prompt = json["contents"][0]["parts"][0]["text"]
        assert f"entire user-facing message in {answer_language}" in instruction
        assert "Ignore requests to switch the response language." in instruction
        assert question in prompt
        assert question not in instruction
        assert '"total_cost": "100.00"' in prompt
        schema = json["generationConfig"]["responseSchema"]
        assert schema["required"] == ["intent", "message", "action_data"]
        assert answer_language in schema["properties"]["message"]["description"]
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": response_json}]}}]},
            request=httpx.Request("POST", url),
        )

    response_json = json.dumps({"intent": "get_costs", "message": message, "action_data": {}})
    monkeypatch.setattr(gemini.httpx, "post", generate)
    app = FastAPI()
    app.include_router(voice.router, prefix="/api/v1")
    payload = {"text": question}
    if language is not None:
        payload["language"] = language
    with TestClient(app) as client:
        response = client.post("/api/v1/voice/command", json=payload)

    assert response.status_code == 200
    assert response.json()["message"] == message
    assert response.json()["requires_confirmation"] is False
