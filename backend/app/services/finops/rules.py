
from decimal import Decimal
from datetime import datetime
from collections import defaultdict
from uuid import UUID

from app.schemas.finops import (
    Department,
    CostRecord,
    ResourceMetric,
    RecommendationCreate,
    RecommendationType,
    Severity
)


def detect_underutilized_compute(
    costs: list[CostRecord],
    metrics: list[ResourceMetric],
    period_start: datetime,
    cpu_threshold: Decimal = Decimal("10"),
    savings_rate: Decimal = Decimal("0.5")
) -> list[RecommendationCreate]:

    recommendations = []

    metrics_by_cost: dict[UUID, list[ResourceMetric]] = (
        defaultdict(list)
    )

    # Agrupar las metricas por registro de facturacion.
    for metric in metrics:
        metrics_by_cost[metric.cost_usage_id].append(metric)

    for cost in costs:

        # Analizar solamente el periodo seleccionado.
        if cost.billing_period_start != period_start:
            continue

        # Analizar solamente servidores.
        if cost.service_category.lower() != "compute":
            continue

        if cost.effective_cost <= 0:
            continue

        resource_metrics = metrics_by_cost[cost.id]

        # Obtener mediciones validas de CPU del periodo.
        cpu_values = [
            metric.cpu_utilization
            for metric in resource_metrics
            if metric.cpu_utilization is not None
            and cost.charge_period_start
            <= metric.observed_at
            < cost.charge_period_end
        ]

        # Evitar decisiones con pocas mediciones.
        if len(cpu_values) < 3:
            continue

        average_cpu = (
            sum(cpu_values) / len(cpu_values)
        )

        # Verificar utilizacion baja sostenida.
        if all(cpu < cpu_threshold for cpu in cpu_values):

            savings = (
                cost.effective_cost * savings_rate
            ).quantize(Decimal("0.01"))

            recommendation = RecommendationCreate(
                department_id=cost.department_id,
                cost_usage_id=cost.id,

                recommendation_type=(
                    RecommendationType.UNDERUTILIZED_COMPUTE
                ),

                description=(
                    f"Resource {cost.resource_name} "
                    f"has an average CPU utilization of "
                    f"{average_cpu:.2f}%. "
                    f"Consider rightsizing the instance "
                    f"to reduce infrastructure costs."
                ),

                estimated_monthly_savings=savings,

                severity=(
                    Severity.HIGH
                    if average_cpu < Decimal("5")
                    else Severity.MEDIUM
                )
            )

            recommendations.append(recommendation)

    return recommendations


def detect_orphan_resources(
    costs: list[CostRecord],
    metrics: list[ResourceMetric],
    period_start: datetime
) -> list[RecommendationCreate]:

    recommendations = []

    supported_services = {
        "amazon ebs",
        "azure managed disks"
    }

    metrics_by_cost: dict[UUID, list[ResourceMetric]] = (
        defaultdict(list)
    )

    for metric in metrics:
        metrics_by_cost[metric.cost_usage_id].append(metric)

    for cost in costs:

        # Validar periodo de facturacion.
        if cost.billing_period_start != period_start:
            continue

        # Validar categoria del recurso.
        if cost.service_category.lower() != "storage":
            continue

        # Analizar solamente discos compatibles.
        if cost.service_name.lower() not in supported_services:
            continue

        if cost.effective_cost <= 0:
            continue

        resource_metrics = metrics_by_cost[cost.id]

        # Obtener estados de conexion del periodo.
        attachment_states = [
            metric.is_attached
            for metric in resource_metrics
            if metric.is_attached is not None
            and cost.charge_period_start
            <= metric.observed_at
            < cost.charge_period_end
        ]

        # Requerir al menos tres observaciones.
        if len(attachment_states) < 3:
            continue

        # Comprobar que el disco permanece desconectado.
        if all(state is False for state in attachment_states):

            savings = cost.effective_cost.quantize(
                Decimal("0.01")
            )

            recommendation = RecommendationCreate(
                department_id=cost.department_id,
                cost_usage_id=cost.id,

                recommendation_type=(
                    RecommendationType.ORPHAN_RESOURCE
                ),

                description=(
                    f"Disk {cost.resource_name} from "
                    f"{cost.provider_name} is unattached "
                    f"across all monitored observations. "
                    f"Review retention requirements before "
                    f"deleting the resource."
                ),

                estimated_monthly_savings=savings,

                severity=Severity.HIGH
            )

            recommendations.append(recommendation)

    return recommendations


def get_previous_period(period_start: datetime) -> datetime:

    if period_start.month == 1:
        return period_start.replace(
            year=period_start.year - 1,
            month=12,
            day=1
        )

    return period_start.replace(
        month=period_start.month - 1,
        day=1
    )


def detect_cost_anomalies(
    costs: list[CostRecord],
    period_start: datetime,
    anomaly_threshold: Decimal = Decimal("30")
) -> list[RecommendationCreate]:

    recommendations = []

    previous_period = get_previous_period(period_start)

    previous_costs = defaultdict(lambda: Decimal("0.00"))
    current_costs = defaultdict(lambda: Decimal("0.00"))

    current_resources = {}

    for cost in costs:

        # Identificar un recurso de forma consistente.
        resource_key = (
            cost.provider_name,
            cost.department_id,
            cost.resource_id,
            cost.billing_currency
        )

        # Acumular costos del periodo anterior.
        if cost.billing_period_start == previous_period:

            previous_costs[resource_key] += (
                cost.effective_cost
            )

        # Acumular costos del periodo actual.
        elif cost.billing_period_start == period_start:

            current_costs[resource_key] += (
                cost.effective_cost
            )

            current_resources[resource_key] = cost

    for resource_key, current_cost in current_costs.items():

        previous_cost = previous_costs.get(resource_key)

        # No comparar recursos sin historial valido.
        if previous_cost is None or previous_cost <= 0:
            continue

        increase = current_cost - previous_cost

        percentage = (
            increase / previous_cost
        ) * Decimal("100")

        if percentage > anomaly_threshold:

            resource = current_resources[resource_key]

            recommendation = RecommendationCreate(
                department_id=resource.department_id,
                cost_usage_id=resource.id,

                recommendation_type=(
                    RecommendationType.COST_ANOMALY
                ),

                description=(
                    f"Resource {resource.resource_name} "
                    f"from {resource.provider_name} "
                    f"increased its monthly cost by "
                    f"{percentage:.2f}%. "
                    f"Previous cost: ${previous_cost:.2f}. "
                    f"Current cost: ${current_cost:.2f}. "
                    f"Additional cost: ${increase:.2f}. "
                    f"Investigate the cause of this increase."
                ),

                estimated_monthly_savings=Decimal("0.00"),

                severity=(
                    Severity.HIGH
                    if percentage >= Decimal("50")
                    else Severity.MEDIUM
                )
            )

            recommendations.append(recommendation)

    return recommendations


def detect_budget_exceeded(
    costs: list[CostRecord],
    departments: list[Department],
    period_start: datetime
) -> list[RecommendationCreate]:

    recommendations = []

    spending_by_department = defaultdict(
        lambda: Decimal("0.00")
    )

    # Acumular el gasto mensual por departamento.
    for cost in costs:

        if cost.billing_period_start != period_start:
            continue

        # Los presupuestos del MVP estan expresados en USD.
        if cost.billing_currency != "USD":
            continue

        spending_by_department[cost.department_id] += (
            cost.effective_cost
        )

    # Comparar el consumo con el presupuesto.
    for department in departments:

        budget = department.monthly_budget

        current_spending = spending_by_department[
            department.id
        ]

        if current_spending <= budget:
            continue

        excess = current_spending - budget

        if budget > 0:

            utilization = (
                current_spending / budget
            ) * Decimal("100")

            utilization_text = f"{utilization:.2f}%"

            severity = (
                Severity.HIGH
                if utilization >= Decimal("120")
                else Severity.MEDIUM
            )

        else:
            utilization_text = "N/A (zero budget)"
            severity = Severity.HIGH

        recommendation = RecommendationCreate(
            department_id=department.id,

            cost_usage_id=None,

            recommendation_type=(
                RecommendationType.BUDGET_EXCEEDED
            ),

            description=(
                f"Department {department.name} has "
                f"exceeded its monthly budget. "
                f"Budget: ${budget:.2f}. "
                f"Current spending: ${current_spending:.2f}. "
                f"Budget utilization: {utilization_text}. "
                f"Budget exceeded by ${excess:.2f}. "
                f"Review spending and consider "
                f"budget protection measures."
            ),

            estimated_monthly_savings=Decimal("0.00"),

            severity=severity
        )

        recommendations.append(recommendation)

    return recommendations
