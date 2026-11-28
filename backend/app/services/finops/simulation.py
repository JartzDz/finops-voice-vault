
from datetime import datetime, timezone
from decimal import Decimal
from collections import defaultdict

from app.repositories.finops_repository import FinOpsRepository
from app.services.finops.queries import FinOpsQueries

from app.schemas.finops import (
    SimulationRequest,
    SimulationResponse,
    DepartmentSimulation,
    RecommendationType,
    RecommendationStatus
)


class FinOpsSimulation:

    SIMULATABLE_TYPES = {
        RecommendationType.UNDERUTILIZED_COMPUTE,
        RecommendationType.ORPHAN_RESOURCE
    }

    ELIGIBLE_STATUSES = {
        RecommendationStatus.PENDING,
        RecommendationStatus.APPROVED
    }

    def __init__(
        self,
        repository: FinOpsRepository | None = None
    ):

        self.repository = (
            repository
            if repository is not None
            else FinOpsRepository()
        )

        self.queries = FinOpsQueries(self.repository)

    @staticmethod
    def calculate_utilization(
        spending: Decimal,
        budget: Decimal
    ) -> Decimal | None:

        if budget <= 0:
            return None

        return (
            spending / budget * Decimal("100")
        ).quantize(Decimal("0.01"))

    def simulate(
        self,
        request: SimulationRequest
    ) -> SimulationResponse:

        period_start = datetime(
            request.year,
            request.month,
            1,
            tzinfo=timezone.utc
        )

        departments = self.repository.get_departments()

        if request.department_id is not None:

            departments = [
                department for department in departments
                if department.id == request.department_id
            ]

            if not departments:
                raise ValueError("Department not found")

        department_ids = {
            department.id for department in departments
        }

        costs = self.queries.get_costs(
            period_start=period_start,
            department_id=request.department_id
        ).records

        recommendations = (
            self.repository.get_recommendations()
        )

        # Seleccionar recomendaciones elegibles.

        selected = [
            recommendation
            for recommendation in recommendations
            if recommendation.period_start == period_start
            and recommendation.department_id in department_ids
            and recommendation.status in self.ELIGIBLE_STATUSES
            and recommendation.recommendation_type
                in self.SIMULATABLE_TYPES
            and recommendation.recommendation_type
                in request.recommendation_types
        ]

        # Filtrar por recomendaciones específicas.

        if request.recommendation_ids is not None:

            requested_ids = set(
                request.recommendation_ids
            )

            selected = [
                recommendation
                for recommendation in selected
                if recommendation.id in requested_ids
            ]

            found_ids = {
                recommendation.id
                for recommendation in selected
            }

            if requested_ids - found_ids:
                raise ValueError(
                    "One or more recommendations are "
                    "invalid or not eligible for simulation"
                )

        # Acumular gastos y ahorros por departamento.

        spending_by_department = defaultdict(
            lambda: Decimal("0.00")
        )

        savings_by_department = defaultdict(
            lambda: Decimal("0.00")
        )

        for cost in costs:

            spending_by_department[cost.department_id] += (
                cost.effective_cost
            )

        costs_by_id = {cost.id: cost for cost in costs}
        seen_cost_ids = set()
        for recommendation in selected:
            cost = costs_by_id.get(recommendation.cost_usage_id)
            if cost is None or cost.department_id != recommendation.department_id:
                raise ValueError("Recommendation refers to an unavailable cost")
            if cost.id in seen_cost_ids:
                raise ValueError("Multiple recommendations refer to the same cost")
            seen_cost_ids.add(cost.id)
            if recommendation.estimated_monthly_savings > max(cost.effective_cost, Decimal("0")):
                raise ValueError("Recommendation savings exceed the associated cost")

            savings_by_department[
                recommendation.department_id
            ] += recommendation.estimated_monthly_savings

        # Simular el impacto financiero.

        department_results = []

        for department in departments:

            spending = spending_by_department[
                department.id
            ]

            savings = savings_by_department[
                department.id
            ]

            budget = department.monthly_budget

            # Evitar ahorros superiores al gasto disponible.
            savings = min(
                savings,
                max(spending, Decimal("0.00"))
            )

            projected_spending = spending - savings

            department_results.append(
                DepartmentSimulation(
                    department_id=department.id,
                    department_name=department.name,

                    monthly_budget=budget,

                    current_spending=spending,

                    projected_spending=projected_spending,

                    estimated_monthly_savings=savings,

                    current_budget_utilization=(
                        self.calculate_utilization(
                            spending,
                            budget
                        )
                    ),

                    projected_budget_utilization=(
                        self.calculate_utilization(
                            projected_spending,
                            budget
                        )
                    ),

                    budget_exceeded_before=(
                        spending > budget
                    ),

                    budget_exceeded_after=(
                        projected_spending > budget
                    )
                )
            )

        # Consolidar los resultados.

        total_cost = sum(
            (
                item.current_spending
                for item in department_results
            ),
            Decimal("0.00")
        )

        monthly_savings = sum(
            (
                item.estimated_monthly_savings
                for item in department_results
            ),
            Decimal("0.00")
        )

        return SimulationResponse(
            period_start=period_start,

            current_total_cost=total_cost,

            projected_total_cost=(
                total_cost - monthly_savings
            ),

            estimated_monthly_savings=monthly_savings,

            estimated_annual_savings=(
                monthly_savings * 12
            ),

            projection_months=request.projection_months,

            projected_total_savings=(
                monthly_savings * request.projection_months
            ),

            selected_recommendations=len(selected),

            recommendations=selected,

            departments=department_results,

            disclaimer=(
                "Simulation based on synthetic cloud cost "
                "data. Savings are estimates, not realized "
                "financial returns. No cloud resources or "
                "blockchain transactions have been modified."
            )
        )
