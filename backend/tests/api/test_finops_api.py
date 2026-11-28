from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.test_finops import DemoRepository, PERIOD
from app.main import app
from app.core.config import settings
from app.schemas.finops import Recommendation
from app.services.finops.engine import FinOpsEngine
from app.services.finops.queries import FinOpsQueries
from app.services.finops.simulation import FinOpsSimulation
import app.api.v1.endpoints.finops as endpoints


@pytest.fixture
def api(monkeypatch):
    repo = DemoRepository()
    for i, item in enumerate(FinOpsEngine(repo).analyze(PERIOD).recommendations):
        repo.recommendations.append(Recommendation(**item.model_dump(), id=uuid4(), period_start=PERIOD, deduplication_key=str(i), created_at=PERIOD))
    monkeypatch.setattr(endpoints, 'FinOpsEngine', lambda: FinOpsEngine(repo))
    monkeypatch.setattr(endpoints, 'FinOpsQueries', lambda: FinOpsQueries(repo))
    monkeypatch.setattr(endpoints, 'FinOpsSimulation', lambda: FinOpsSimulation(repo))
    monkeypatch.setattr(settings, 'ADMIN_API_KEY', 'test-key')
    return TestClient(app), repo


def test_read_endpoints_and_decimal_json(api):
    client, _ = api
    response = client.get('/api/v1/dashboard')
    assert response.status_code == 200
    assert response.json()['estimated_monthly_savings'] == '1756.72'
    assert isinstance(response.json()['total_cost'], str)
    assert client.get('/api/v1/costs?provider=AWS').status_code == 200
    assert client.get('/api/v1/departments').json()['total_departments'] == 4
    assert client.get('/api/v1/recommendations?recommendation_type=orphan_resource').json()['total_recommendations'] == 6
    assert client.get('/api/v1/recommendations?status=bogus').status_code == 422


def test_simulation_valid_and_invalid(api):
    client, _ = api
    response = client.post('/api/v1/simulate', json={'recommendation_types': ['underutilized_compute'], 'projection_months': 12})
    assert response.status_code == 200
    assert response.json()['estimated_monthly_savings'] == '1261.95'
    assert client.post('/api/v1/simulate', json={'recommendation_ids': [str(uuid4())]}).status_code == 400
    assert client.post('/api/v1/simulate', json={'projection_months': 37}).status_code == 422


def test_analyze_auth_and_persistence_response(api, monkeypatch):
    client, repo = api
    def save(recommendations, period_start):
        return repo.recommendations
    monkeypatch.setattr(repo, 'save_recommendations', save, raising=False)
    assert client.post('/api/v1/analyze').status_code == 403
    response = client.post('/api/v1/analyze', headers={'X-Admin-Key': 'test-key'})
    assert response.status_code == 200
    assert response.json()['persisted_count'] == 17
    assert response.json()['recommendations'][0]['id']


def test_data_service_errors_do_not_expose_details(api, monkeypatch):
    import httpx
    client, repo = api
    def fail():
        raise httpx.ConnectError('private upstream detail')
    monkeypatch.setattr(repo, 'get_departments', fail)
    response = client.get('/api/v1/dashboard')
    assert response.status_code == 503
    assert response.json() == {'detail': 'Data service unavailable'}
    assert 'private upstream detail' not in response.text


def test_vault_idempotency_contract(api):
    client, _ = api
    headers = {'X-Admin-Key': 'test-key'}
    request = {'department_id': str(uuid4()), 'amount': '10.00', 'idempotency_key': str(uuid4()), 'confirmed': True}
    assert client.post('/api/v1/vault/transfer', json=request).status_code == 403
    for invalid in ({'idempotency_key': 'invalid'}, {'amount': 10}, {'amount': '0.0000001'}, {'amount': '-1'}):
        assert client.post('/api/v1/vault/transfer', json={**request, **invalid}, headers=headers).status_code == 422
    freeze = {'department_id': str(uuid4()), 'freeze': True, 'reason': 'test', 'idempotency_key': str(uuid4()), 'confirmed': True}
    assert client.post('/api/v1/vault/freeze', json=freeze).status_code == 403
    assert client.post('/api/v1/vault/freeze', json={**freeze, 'idempotency_key': 'invalid'}, headers=headers).status_code == 422
    schema = client.get('/openapi.json').json()['components']['schemas']
    assert schema['TransferRequest']['properties']['idempotency_key']['format'] == 'uuid'
    assert schema['FreezeRequest']['properties']['idempotency_key']['format'] == 'uuid'
