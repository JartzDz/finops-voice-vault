
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.repositories.finops_repository import FinOpsRepository

from app.schemas.finops import (
    CostsResponse,
    DepartmentSummary,
    DepartmentsResponse,
    RecommendationsResponse,
    RecommendationType,
    RecommendationStatus,
    Severity
)


class FinOpsQueries:

    def __init__(
        self,
        repository: FinOpsRepository | None = None
    ):
        self.repository = (
            repository
            if repository is not None
            else FinOpsRepository()
        )

    def get_costs(
        self,
        period_start: datetime,
        provider: str | None = None,
        department_id: UUID | None = None
    ) -> CostsResponse:

        costs = self.repository.get_cost_records()

        costs = [
            cost for cost in costs
            if cost.billing_period_start == period_start
            and cost.billing_currency == "USD"
        ]

        if provider:
            costs = [
                cost for cost in costs
                if cost.provider_name.lower() == provider.lower()
            ]

        if department_id:
            costs = [
                cost for cost in costs
                if cost.department_id == department_id
            ]

        costs.sort(
            key=lambda cost: cost.effective_cost,
            reverse=True
        )

        total_cost = sum(
            (cost.effective_cost for cost in costs),
            Decimal("0.00")
        )

        return CostsResponse(
            period_start=period_start,
            total_records=len(costs),
            total_cost=total_cost,
            records=costs
        )

    def get_departments(
        self,
        period_start: datetime
    ) -> DepartmentsResponse:

        departments = self.repository.get_departments()

        costs = self.get_costs(period_start).records

        recommendations = [
            recommendation
            for recommendation in self.repository.get_recommendations()
            if recommendation.period_start == period_start
        ]

        results = []

        for department in departments:

            spending = sum(
                (
                    cost.effective_cost
                    for cost in costs
                    if cost.department_id == department.id
                ),
                Decimal("0.00")
            )

            department_recommendations = [
                recommendation
                for recommendation in recommendations
                if recommendation.department_id == department.id
            ]

            savings = sum(
                (
                    recommendation.estimated_monthly_savings
                    for recommendation in department_recommendations
                    if recommendation.status in (
                        RecommendationStatus.PENDING,
                        RecommendationStatus.APPROVED
                    )
                ),
                Decimal("0.00")
            )

            budget = department.monthly_budget

            remaining = budget - spending

            utilization = (
                (spending / budget * 100).quantize(
                    Decimal("0.01")
                )
                if budget > 0
                else None
            )

            if spending > budget:
                status = "exceeded"

            elif utilization is not None and utilization >= 80:
                status = "warning"

            else:
                status = "healthy"

            results.append(
                DepartmentSummary(
                    id=department.id,
                    name=department.name,
                    monthly_budget=budget,
                    current_spending=spending,
                    remaining_budget=remaining,
                    budget_utilization=utilization,
                    estimated_monthly_savings=savings,
                    recommendation_count=len(
                        department_recommendations
                    ),
                    status=status
                )
            )

        return DepartmentsResponse(
            period_start=period_start,
            total_departments=len(results),
            departments=results
        )

    def get_recommendations(
        self,
        period_start: datetime,
        recommendation_type: RecommendationType | None = None,
        severity: Severity | None = None,
        status: RecommendationStatus | None = None,
        department_id: UUID | None = None
    ) -> RecommendationsResponse:

        recommendations = [
            recommendation
            for recommendation in self.repository.get_recommendations()
            if recommendation.period_start == period_start
        ]

        if recommendation_type:
            recommendations = [
                item for item in recommendations
                if item.recommendation_type == recommendation_type
            ]

        if severity:
            recommendations = [
                item for item in recommendations
                if item.severity == severity
            ]

        if status:
            recommendations = [
                item for item in recommendations
                if item.status == status
            ]

        if department_id:
            recommendations = [
                item for item in recommendations
                if item.department_id == department_id
            ]

        savings = sum(
            (
                item.estimated_monthly_savings
                for item in recommendations
                if item.status in (
                    RecommendationStatus.PENDING,
                    RecommendationStatus.APPROVED
                )
            ),
            Decimal("0.00")
        )

        return RecommendationsResponse(
            period_start=period_start,
            total_recommendations=len(recommendations),
            estimated_monthly_savings=savings,
            recommendations=recommendations
        )
