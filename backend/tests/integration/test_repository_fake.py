"""Exercise the real repository against an in-memory PostgREST protocol double.

These tests do not prove real PostgreSQL constraints; the optional live audit is read-only.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.repositories.finops_repository import FinOpsRepository
from app.schemas.finops import RecommendationCreate, RecommendationType, Severity
import app.repositories.finops_repository as repository_module


class FakeRecommendations:
    def __init__(self):
        self.rows = {}
        self.write_calls = []

    def table(self, name):
        assert name == 'recommendations'
        return self

    def upsert(self, rows, *, on_conflict, ignore_duplicates):
        self.write_calls.append((on_conflict, ignore_duplicates))
        assert on_conflict == 'deduplication_key' and ignore_duplicates is True
        for row in rows:
            key = row['deduplication_key']
            if key not in self.rows:
                self.rows[key] = {**row, 'id': str(uuid4()), 'created_at': '2026-11-01T00:00:00Z'}
        self.result = []
        return self

    def select(self, fields):
        assert fields == '*'
        return self

    def in_(self, field, keys):
        assert field == 'deduplication_key'
        self.result = [self.rows[k].copy() for k in keys if k in self.rows]
        return self

    def execute(self):
        return SimpleNamespace(data=self.result)


@pytest.fixture
def persistence(monkeypatch):
    fake = FakeRecommendations()
    monkeypatch.setattr(repository_module, 'supabase', fake)
    return FinOpsRepository(), fake


@pytest.mark.parametrize('state', ['pending', 'approved', 'applied', 'rejected'])
def test_repeated_save_preserves_id_status_and_values(persistence, state):
    repo, fake = persistence
    rec = RecommendationCreate(department_id=uuid4(), cost_usage_id=uuid4(), recommendation_type=RecommendationType.UNDERUTILIZED_COMPUTE, description='original', severity=Severity.MEDIUM, estimated_monthly_savings='10')
    period = datetime(2026, 11, 1, tzinfo=timezone.utc)
    original = repo.save_recommendations([rec], period)[0]
    fake.rows[original.deduplication_key]['status'] = state
    updated = rec.model_copy(update={'description': 'new', 'estimated_monthly_savings': Decimal('99')})
    saved = repo.save_recommendations([updated], period)[0]
    assert len(fake.rows) == 1
    assert saved.id == original.id and saved.status.value == state
    assert saved.description == 'original' and saved.estimated_monthly_savings == 10


def test_budget_alerts_distinct_per_period_and_utc(persistence):
    repo, fake = persistence
    rec = RecommendationCreate(department_id=uuid4(), recommendation_type=RecommendationType.BUDGET_EXCEEDED, description='budget', severity=Severity.HIGH)
    november = datetime(2026, 11, 1, tzinfo=timezone.utc)
    local_equivalent = datetime(2026, 10, 31, 19, tzinfo=timezone(timedelta(hours=-5)))
    first = repo.save_recommendations([rec], november)[0]
    assert repo.save_recommendations([rec], local_equivalent)[0].id == first.id
    december = repo.save_recommendations([rec], datetime(2026, 12, 1, tzinfo=timezone.utc))[0]
    assert december.id != first.id and len(fake.rows) == 2
    with pytest.raises(ValueError):
        repo.save_recommendations([rec], datetime(2026, 11, 1))
    with pytest.raises(ValueError):
        repo.save_recommendations([rec], datetime(2026, 11, 2, tzinfo=timezone.utc))
