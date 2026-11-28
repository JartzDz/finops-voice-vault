from copy import deepcopy
from decimal import Decimal
from uuid import uuid4

import pytest

from tests.test_finops import DemoRepository, PERIOD
from app.schemas.finops import Recommendation, RecommendationStatus, SimulationRequest
from app.services.finops.engine import FinOpsEngine
from app.services.finops.simulation import FinOpsSimulation


@pytest.fixture
def populated():
    repo = DemoRepository()
    for i, item in enumerate(FinOpsEngine(repo).analyze(PERIOD).recommendations):
        repo.recommendations.append(Recommendation(**item.model_dump(), id=uuid4(), period_start=PERIOD, deduplication_key=str(i), created_at=PERIOD))
    return repo


def test_filters_projection_and_no_mutation(populated):
    before = deepcopy(populated.__dict__)
    service = FinOpsSimulation(populated)
    engineering = next(d for d in populated.departments if d.name == 'Engineering')
    result = service.simulate(SimulationRequest(department_id=engineering.id, recommendation_types=['underutilized_compute'], projection_months=3))
    assert result.selected_recommendations == 8
    assert result.estimated_monthly_savings == Decimal('1261.95')
    assert result.projected_total_savings == Decimal('3785.85')
    assert len(result.departments) == 1 and result.departments[0].budget_exceeded_after
    assert populated.__dict__ == before


def test_uuid_selection_and_ineligible_status(populated):
    rec = populated.recommendations[0]
    service = FinOpsSimulation(populated)
    result = service.simulate(SimulationRequest(recommendation_ids=[rec.id, rec.id]))
    assert result.selected_recommendations == 1
    assert result.estimated_monthly_savings == rec.estimated_monthly_savings
    rec.status = RecommendationStatus.APPLIED
    with pytest.raises(ValueError, match='not eligible'):
        service.simulate(SimulationRequest(recommendation_ids=[rec.id]))
    assert service.simulate(SimulationRequest()).selected_recommendations == 13


def test_savings_cannot_exceed_associated_cost(populated):
    populated.recommendations[0].estimated_monthly_savings = Decimal('100000')
    with pytest.raises(ValueError, match='exceed'):
        FinOpsSimulation(populated).simulate(SimulationRequest())
