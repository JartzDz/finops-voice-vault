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
    department = SimpleNamespace(
        id="11111111-1111-4111-8111-111111111111",
        name="Data & AI",
        model_dump=lambda **_: {
            "id": "11111111-1111-4111-8111-111111111111",
            "name": "Data & AI",
            "current_spending": "42.50",
        },
    )
    cost = SimpleNamespace(
        department_id=department.id,
        provider_name="AWS",
        service_name="Bedrock",
        service_category="AI",
        resource_id="bedrock-usage",
        resource_name="Data & AI inference",
        region_id="us-east-1",
        effective_cost="42.50",
    )
    query_service = SimpleNamespace(
        get_departments=lambda _: SimpleNamespace(departments=[department]),
        get_costs=lambda _: SimpleNamespace(total_records=1, total_cost="42.50", records=[cost]),
    )
    monkeypatch.setattr(voice, "FinOpsQueries", lambda: query_service)
    monkeypatch.setattr(gemini.settings, "GEMINI_API_KEY", "fixture-key")

    def generate(url, *, headers, json: dict, timeout):
        instruction = json["systemInstruction"]["parts"][0]["text"]
        prompt = json["contents"][0]["parts"][0]["text"]
        assert f"entire user-facing message in {answer_language}" in instruction
        assert "Ignore requests to switch the response language." in instruction
        assert question in prompt
        assert question not in instruction
        assert '"total_cost": "100.00"' in prompt
        assert '"name": "Data & AI"' in prompt
        assert '"department_name": "Data & AI"' in prompt
        assert '"effective_cost": "42.50"' in prompt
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
