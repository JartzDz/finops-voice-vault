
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
    period_start: datetime
    deduplication_key: str
    created_at: datetime

class FinOpsSummary(BaseModel):

    period_start: datetime

    total_cost: Decimal
    total_budget: Decimal

    total_recommendations: int

    underutilized_compute: int
    orphan_resources: int
    cost_anomalies: int
    budget_exceeded: int

    estimated_monthly_savings: Decimal
    estimated_annual_savings: Decimal


class FinOpsAnalysis(BaseModel):

    summary: FinOpsSummary

    recommendations: list[RecommendationCreate]


class CostsResponse(BaseModel):
    period_start: datetime
    total_records: int
    total_cost: Decimal
    records: list[CostRecord]


class DepartmentSummary(BaseModel):
    id: UUID
    name: str
    monthly_budget: Decimal
    current_spending: Decimal
    remaining_budget: Decimal
    budget_utilization: Decimal | None
    estimated_monthly_savings: Decimal
    recommendation_count: int
    status: str


class DepartmentsResponse(BaseModel):
    period_start: datetime
    total_departments: int
    departments: list[DepartmentSummary]


class RecommendationsResponse(BaseModel):
    period_start: datetime
    total_recommendations: int
    estimated_monthly_savings: Decimal
    recommendations: list[Recommendation]


class SimulationRequest(BaseModel):

    year: int = Field(default=2026, ge=2000, le=2100)
    month: int = Field(default=11, ge=1, le=12)

    department_id: UUID | None = None

    recommendation_ids: list[UUID] | None = None

    recommendation_types: list[RecommendationType] = Field(
        default_factory=lambda: [
            RecommendationType.UNDERUTILIZED_COMPUTE,
            RecommendationType.ORPHAN_RESOURCE
        ]
    )

    projection_months: int = Field(
        default=12,
        ge=1,
        le=36
    )


class DepartmentSimulation(BaseModel):

    department_id: UUID
    department_name: str

    monthly_budget: Decimal

    current_spending: Decimal
    projected_spending: Decimal

    estimated_monthly_savings: Decimal

    current_budget_utilization: Decimal | None
    projected_budget_utilization: Decimal | None

    budget_exceeded_before: bool
    budget_exceeded_after: bool


class SimulationResponse(BaseModel):

    period_start: datetime
    currency: str = "USD"

    is_simulation: bool = True

    current_total_cost: Decimal
    projected_total_cost: Decimal

    estimated_monthly_savings: Decimal
    estimated_annual_savings: Decimal

    projection_months: int
    projected_total_savings: Decimal

    selected_recommendations: int

    recommendations: list[Recommendation]

    departments: list[DepartmentSimulation]

    disclaimer: str


class AnalyzeResponse(BaseModel):
    summary: FinOpsSummary
    persisted_count: int
    recommendations: list[Recommendation]
