
from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class RecommendationType(str, Enum):
    ORPHAN_RESOURCE = "orphan_resource"
    UNDERUTILIZED_COMPUTE = "underutilized_compute"
    COST_ANOMALY = "cost_anomaly"
    BUDGET_EXCEEDED = "budget_exceeded"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RecommendationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    APPLIED = "applied"
    REJECTED = "rejected"


class Department(BaseModel):
    id: UUID
    name: str
    monthly_budget: Decimal = Field(ge=0)


class CostRecord(BaseModel):
    id: UUID
    department_id: UUID

    provider_name: str
    service_name: str
    service_category: str

    resource_id: str
    resource_name: str | None = None
    region_id: str | None = None

    billing_currency: str = "USD"

    billed_cost: Decimal
    effective_cost: Decimal

    consumed_quantity: Decimal | None = None
    consumed_unit: str | None = None

    billing_period_start: datetime
    billing_period_end: datetime

    charge_period_start: datetime
    charge_period_end: datetime

    is_synthetic: bool = True


class ResourceMetric(BaseModel):
    id: UUID
    cost_usage_id: UUID

    cpu_utilization: Decimal | None = Field(
        default=None,
        ge=0,
        le=100
    )

    is_attached: bool | None = None
    observed_at: datetime


class RecommendationCreate(BaseModel):
    department_id: UUID
    cost_usage_id: UUID | None = None

    recommendation_type: RecommendationType
    description: str

    estimated_monthly_savings: Decimal = Field(
        default=Decimal("0.00"),
        ge=0
    )

    severity: Severity

    status: RecommendationStatus = (
        RecommendationStatus.PENDING
    )


class Recommendation(RecommendationCreate):
    id: UUID
    created_at: datetime
