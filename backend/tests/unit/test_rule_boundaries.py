from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from tests.test_finops import DemoRepository, PERIOD
from app.services.finops.rules import (
    detect_underutilized_compute, detect_orphan_resources,
    detect_cost_anomalies, detect_budget_exceeded,
)


@pytest.fixture
def demo():
    return DemoRepository()


def samples(repo, name):
    cost = next(c for c in repo.costs if c.resource_name == name and c.billing_period_start == PERIOD)
    return cost, [m.model_copy(deep=True) for m in repo.metrics if m.cost_usage_id == cost.id]


@pytest.mark.parametrize('value,expected', [('9.99', 1), ('10', 0), ('10.01', 0)])
def test_cpu_threshold(demo, value, expected):
    cost, metrics = samples(demo, 'underutilized-01')
    for m in metrics:
        m.cpu_utilization = Decimal(value)
    assert len(detect_underutilized_compute([cost], metrics, PERIOD)) == expected


def test_cpu_insufficient_and_outside_period(demo):
    cost, metrics = samples(demo, 'underutilized-01')
    assert not detect_underutilized_compute([cost], metrics[:2], PERIOD)
    metrics[0].observed_at = cost.charge_period_end
    assert not detect_underutilized_compute([cost], metrics, PERIOD)
    for metric in metrics:
        metric.cpu_utilization = None
    assert not detect_underutilized_compute([cost], metrics, PERIOD)


def test_disks_require_supported_service_and_sustained_detachment(demo):
    cost, metrics = samples(demo, 'orphan-disk-01')
    assert len(detect_orphan_resources([cost], metrics, PERIOD)) == 1
    metrics[0].is_attached = True
    assert not detect_orphan_resources([cost], metrics, PERIOD)
    metrics[0].is_attached = None
    assert not detect_orphan_resources([cost], metrics, PERIOD)
    metrics[0].is_attached = False
    assert not detect_orphan_resources([cost.model_copy(update={'service_name': 'Amazon S3'})], metrics, PERIOD)
    assert not detect_orphan_resources([cost], metrics[:2], PERIOD)


@pytest.mark.parametrize('current,expected', [('129.99', 0), ('130.00', 0), ('130.01', 1)])
def test_anomaly_threshold(demo, current, expected):
    cost, _ = samples(demo, 'underutilized-01')
    old = cost.model_copy(update={'billing_period_start': datetime(2026, 10, 1, tzinfo=timezone.utc), 'effective_cost': Decimal('100')})
    now = cost.model_copy(update={'effective_cost': Decimal(current)})
    assert len(detect_cost_anomalies([old, now], PERIOD)) == expected
    assert not detect_cost_anomalies([old.model_copy(update={'effective_cost': Decimal('0')}), now], PERIOD)
    assert not detect_cost_anomalies([now], PERIOD)


def test_budget_zero_boundary_and_currency(demo):
    department = demo.departments[0]
    cost, _ = samples(demo, 'underutilized-01')
    cost = cost.model_copy(update={'department_id': department.id, 'effective_cost': Decimal('100')})
    assert not detect_budget_exceeded([cost], [department.model_copy(update={'monthly_budget': Decimal('100')})], PERIOD)
    assert len(detect_budget_exceeded([cost], [department.model_copy(update={'monthly_budget': Decimal('0')})], PERIOD)) == 1
    assert not detect_budget_exceeded([cost.model_copy(update={'billing_currency': 'EUR'})], [department.model_copy(update={'monthly_budget': Decimal('0')})], PERIOD)
