
from datetime import datetime
from decimal import Decimal

from app.core.config import settings
from app.repositories.finops_repository import FinOpsRepository

from app.services.finops.rules import (
    detect_underutilized_compute,
    detect_orphan_resources,
    detect_cost_anomalies,
    detect_budget_exceeded
)


def print_recommendations(title, recommendations):

    print("\n" + "=" * 50)
    print(title)
    print("=" * 50)

    for index, recommendation in enumerate(
        recommendations, start=1
    ):
        print(f"\nRecomendacion #{index}")
        print(recommendation.description)
        print(f"Severidad: {recommendation.severity.value}")

        print(
            f"Ahorro mensual: "
            f"${recommendation.estimated_monthly_savings:,.2f}"
        )

    total = sum(
        (
            recommendation.estimated_monthly_savings
            for recommendation in recommendations
        ),
        Decimal("0.00")
    )

    print(f"\nRecursos detectados: {len(recommendations)}")
    print(f"Ahorro mensual potencial: ${total:,.2f}")

    return total


def main():

    repository = FinOpsRepository()

    departments = repository.get_departments()
    costs = repository.get_cost_records()
    metrics = repository.get_resource_metrics()

    period_start = datetime.fromisoformat(
        "2026-11-01T00:00:00+00:00"
    )

    underutilized = detect_underutilized_compute(
        costs=costs,
        metrics=metrics,
        period_start=period_start,
        cpu_threshold=Decimal(str(settings.CPU_THRESHOLD)),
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

    compute_savings = print_recommendations(
        "UNDERUTILIZED COMPUTE",
        underutilized
    )

    orphan_savings = print_recommendations(
        "ORPHAN RESOURCES",
        orphan_resources
    )

    cost_savings = print_recommendations(
        "COST ANOMALIES",
        cost_anomalies
    )
    
    

    total_savings = compute_savings + orphan_savings

    total_recommendations = (
        len(underutilized)
        + len(orphan_resources)
        + len(cost_anomalies)
    )

    print("\n" + "=" * 50)
    print("FINOPS ENGINE - SUMMARY")
    print("=" * 50)

    print(f"Servidores subutilizados: {len(underutilized)}")
    print(f"Discos huerfanos: {len(orphan_resources)}")
    print(f"Anomalias de costos: {len(cost_anomalies)}")

    print(f"Total recomendaciones: {total_recommendations}")

    print(f"Ahorro mensual potencial: ${total_savings:,.2f}")
    print(f"Ahorro anual proyectado: ${total_savings * 12:,.2f}")


if __name__ == "__main__":
    main()
