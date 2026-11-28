
from collections import Counter
from datetime import datetime
from decimal import Decimal

from app.core.config import settings

from app.repositories.finops_repository import (
    FinOpsRepository
)

from app.schemas.finops import (
    FinOpsSummary,
    FinOpsAnalysis,
    RecommendationType,
    Recommendation
)

from app.services.finops.rules import (
    detect_underutilized_compute,
    detect_orphan_resources,
    detect_cost_anomalies,
    detect_budget_exceeded
)


class FinOpsEngine:

    def __init__(
        self,
        repository: FinOpsRepository | None = None
    ):
        self.repository = (
            repository
            if repository is not None
            else FinOpsRepository()
        )

    def analyze(
        self,
        period_start: datetime
    ) -> FinOpsAnalysis:

        departments = self.repository.get_departments()
        costs = self.repository.get_cost_records()
        metrics = self.repository.get_resource_metrics()

        # El MVP trabaja exclusivamente con USD.
        costs = [
            cost for cost in costs
            if cost.billing_currency == "USD"
        ]

        # Ejecutar las cuatro reglas financieras.

        underutilized = detect_underutilized_compute(
            costs=costs,
            metrics=metrics,
            period_start=period_start,
            cpu_threshold=Decimal(
                str(settings.CPU_THRESHOLD)
            ),
            savings_rate=Decimal(
                str(settings.RIGHTSIZING_SAVINGS_RATE)
            )
        )

        orphan_resources = detect_orphan_resources(
            costs=costs,
            metrics=metrics,
            period_start=period_start
        )

        cost_anomalies = detect_cost_anomalies(
            costs=costs,
            period_start=period_start,
            anomaly_threshold=Decimal(
                str(settings.ANOMALY_THRESHOLD)
            )
        )

        budget_alerts = detect_budget_exceeded(
            costs=costs,
            departments=departments,
            period_start=period_start
        )

        # Consolidar las recomendaciones.

        recommendations = [
            *underutilized,
            *orphan_resources,
            *cost_anomalies,
            *budget_alerts
        ]

        counts = Counter(
            recommendation.recommendation_type
            for recommendation in recommendations
        )

        # Calcular el costo del periodo seleccionado.

        total_cost = sum(
            (
                cost.effective_cost
                for cost in costs
                if cost.billing_period_start == period_start
            ),
            Decimal("0.00")
        )

        total_budget = sum(
            (
                department.monthly_budget
                for department in departments
            ),
            Decimal("0.00")
        )

        # Calcular los ahorros potenciales.

        monthly_savings = sum(
            (
                recommendation.estimated_monthly_savings
                for recommendation in recommendations
            ),
            Decimal("0.00")
        )

        annual_savings = monthly_savings * 12

        # Construir el resumen financiero.

        summary = FinOpsSummary(
            period_start=period_start,

            total_cost=total_cost,
            total_budget=total_budget,

            total_recommendations=len(recommendations),

            underutilized_compute=counts[
                RecommendationType.UNDERUTILIZED_COMPUTE
            ],

            orphan_resources=counts[
                RecommendationType.ORPHAN_RESOURCE
            ],

            cost_anomalies=counts[
                RecommendationType.COST_ANOMALY
            ],

            budget_exceeded=counts[
                RecommendationType.BUDGET_EXCEEDED
            ],

            estimated_monthly_savings=monthly_savings,
            estimated_annual_savings=annual_savings
        )

        return FinOpsAnalysis(
            summary=summary,
            recommendations=recommendations
        )

    def analyze_and_save(
        self,
        period_start: datetime
    ) -> tuple[FinOpsAnalysis, list[Recommendation]]:

        analysis = self.analyze(period_start)

        saved_recommendations = (
            self.repository.save_recommendations(
                recommendations=analysis.recommendations,
                period_start=period_start
            )
        )

        return analysis, saved_recommendations