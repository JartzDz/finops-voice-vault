from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints import voice
from app.core.config import settings
from app.main import app
from app.schemas.finops import Department, CostRecord, ResourceMetric, SimulationRequest
from app.services.finops.engine import FinOpsEngine
from app.services.finops.rules import detect_underutilized_compute, detect_cost_anomalies, get_previous_period
from app.services.finops.simulation import FinOpsSimulation
from scripts import seed_data

PERIOD = datetime(2026, 11, 1, tzinfo=timezone.utc)


class DemoRepository:
    def __init__(self):
        names = ["Engineering", "Data & AI", "Operations", "Product"]
        budgets = [1500, 2000, 1000, 800]
        self.departments = [Department(id=uuid4(), name=n, monthly_budget=b) for n, b in zip(names, budgets)]
        seed_data.cost_records.clear()
        seed_data.metric_records.clear()
        seed_data.random.seed(42)
        seed_data.generate_data({d.name: str(d.id) for d in self.departments})
        self.costs = [CostRecord.model_validate(c) for c in seed_data.cost_records]
        self.metrics = [ResourceMetric.model_validate(m) for m in seed_data.metric_records]
        self.recommendations = []

    def get_departments(self): return self.departments
    def get_cost_records(self): return self.costs
    def get_resource_metrics(self): return self.metrics
    def get_recommendations(self): return self.recommendations


def test_demo_regression():
    repo = DemoRepository()
    result = FinOpsEngine(repo).analyze(PERIOD)
    summary = result.summary
    assert len(repo.costs) == 40 and len(repo.metrics) == 72
    assert (summary.underutilized_compute, summary.orphan_resources, summary.cost_anomalies, summary.budget_exceeded) == (8, 6, 2, 1)
    assert summary.total_recommendations == 17
    assert summary.estimated_monthly_savings == Decimal("1756.72")
    assert summary.estimated_annual_savings == Decimal("21080.64")
    assert summary.total_budget == Decimal("5300")


def test_cpu_boundary_and_period():
    repo = DemoRepository()
    cost = next(c for c in repo.costs if c.resource_name == "underutilized-01")
    metrics = [m for m in repo.metrics if m.cost_usage_id == cost.id]
    assert len(detect_underutilized_compute([cost], metrics, PERIOD)) == 1
    metrics[0].cpu_utilization = Decimal("10")
    assert not detect_underutilized_compute([cost], metrics, PERIOD)
    metrics[0].cpu_utilization = None
    assert not detect_underutilized_compute([cost], metrics, PERIOD)
    assert not detect_underutilized_compute([cost], repo.metrics, datetime(2026, 10, 1, tzinfo=timezone.utc))


def test_anomaly_boundary_and_year_change():
    repo = DemoRepository()
    assert len(detect_cost_anomalies(repo.costs, PERIOD)) == 2
    assert get_previous_period(datetime(2027, 1, 1, tzinfo=timezone.utc)) == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert not detect_cost_anomalies([], PERIOD)


def test_empty_simulation_and_missing_department():
    repo = DemoRepository()
    result = FinOpsSimulation(repo).simulate(SimulationRequest(recommendation_ids=[]))
    assert result.estimated_monthly_savings == 0
    assert result.selected_recommendations == 0
    with pytest.raises(ValueError, match="Department not found"):
        FinOpsSimulation(repo).simulate(SimulationRequest(department_id=uuid4()))
    with pytest.raises(ValueError, match="invalid or not eligible"):
        FinOpsSimulation(repo).simulate(SimulationRequest(recommendation_ids=[uuid4()]))


def test_api_contracts_and_admin_guard(monkeypatch):
    monkeypatch.setattr(settings, 'GEMINI_API_KEY', '')
    monkeypatch.setattr(voice, 'FinOpsEngine', lambda: FinOpsEngine(DemoRepository()))
    client = TestClient(app)
    assert client.get('/health').status_code == 200
    assert client.get('/openapi.json').status_code == 200
    assert client.get('/api/v1/dashboard?month=13').status_code == 422
    assert client.post('/api/v1/analyze').status_code in (403, 503)
    # Voice needs the FinOps data source and Gemini provider; without local secrets it returns 503.
    assert client.post('/api/v1/voice/command', json={'text': 'hola'}).status_code == 503
    assert client.get('/api/v1/vault/balance').status_code in (403, 503)
    assert client.get('/api/v1/vault/transactions').status_code in (403, 503)
    body = {'department_id': str(uuid4()), 'amount': '1.00', 'idempotency_key': str(uuid4()), 'confirmed': True}
    assert client.post('/api/v1/vault/transfer', json=body).status_code in (403, 503)
    assert client.post('/api/v1/vault/freeze', json={'department_id': str(uuid4()), 'freeze': True, 'reason': 'demo', 'idempotency_key': str(uuid4()), 'confirmed': True}).status_code in (403, 503)


def test_simulation_eligible_and_duplicate_savings():
    from app.schemas.finops import Recommendation, RecommendationStatus
    repo = DemoRepository()
    candidates = FinOpsEngine(repo).analyze(PERIOD).recommendations
    for i, candidate in enumerate(candidates):
        repo.recommendations.append(Recommendation(**candidate.model_dump(), id=uuid4(), period_start=PERIOD, deduplication_key=str(i), created_at=PERIOD))
    simulator = FinOpsSimulation(repo)
    result = simulator.simulate(SimulationRequest())
    assert result.estimated_monthly_savings == Decimal('1756.72')
    engineering = next(d for d in result.departments if d.department_name == 'Engineering')
    assert engineering.projected_spending == Decimal('1861.42')
    assert engineering.budget_exceeded_after
    repo.recommendations[0].status = RecommendationStatus.REJECTED
    assert simulator.simulate(SimulationRequest()).selected_recommendations == 13
    duplicate = repo.recommendations[1].model_copy(update={'id': uuid4(), 'deduplication_key': 'duplicate'})
    repo.recommendations.append(duplicate)
    with pytest.raises(ValueError, match='Multiple recommendations'):
        simulator.simulate(SimulationRequest())
