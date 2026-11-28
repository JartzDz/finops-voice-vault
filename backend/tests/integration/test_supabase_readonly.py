"""Opt-in checks against the configured Supabase instance; never write data."""
import os
from collections import Counter
from datetime import datetime, timezone

import pytest

from app.repositories.finops_repository import FinOpsRepository
from app.services.finops.engine import FinOpsEngine

pytestmark = pytest.mark.skipif(
    os.getenv('FINOPS_TEST_SUPABASE_READONLY') != '1',
    reason='Set FINOPS_TEST_SUPABASE_READONLY=1 to run the live, read-only audit',
)


def test_live_recommendation_keys_and_analysis():
    repo = FinOpsRepository()
    period = datetime(2026, 11, 1, tzinfo=timezone.utc)
    analysis = FinOpsEngine(repo).analyze(period)
    saved = [item for item in repo.get_recommendations() if item.period_start == period]
    assert analysis.summary.total_recommendations == 17
    counts = Counter(item.deduplication_key for item in saved)
    assert all(count == 1 for count in counts.values()), 'Duplicate deduplication keys found'
    expected = {repo.build_deduplication_key(rec, period) for rec in analysis.recommendations}
    missing = expected - counts.keys()
    assert not missing, f'{len(missing)} analyzed recommendations are missing from persisted records'
    assert len({item.id for item in saved}) == len(saved)
