
from datetime import datetime

from app.services.finops.engine import FinOpsEngine


def main():

    engine = FinOpsEngine()

    period_start = datetime.fromisoformat(
        "2026-11-01T00:00:00+00:00"
    )

    analysis, saved = engine.analyze_and_save(
        period_start
    )

    print("=" * 50)
    print("FINOPS VOICE VAULT - PERSISTENCE")
    print("=" * 50)

    print(
        f"Recomendaciones detectadas: "
        f"{analysis.summary.total_recommendations}"
    )

    print(f"Recomendaciones recuperadas: {len(saved)}")

    for recommendation in saved:

        print("\n" + "-" * 50)

        print(f"ID: {recommendation.id}")

        print(
            f"Tipo: "
            f"{recommendation.recommendation_type.value}"
        )

        print(f"Estado: {recommendation.status.value}")

        print(
            f"Ahorro: "
            f"${recommendation.estimated_monthly_savings:,.2f}"
        )

    print("\nPersistencia completada correctamente")


if __name__ == "__main__":
    main()
