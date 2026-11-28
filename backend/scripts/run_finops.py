
from datetime import datetime

from app.services.finops.engine import FinOpsEngine


def main():

    engine = FinOpsEngine()

    period_start = datetime.fromisoformat(
        "2026-11-01T00:00:00+00:00"
    )

    result = engine.analyze(period_start)

    summary = result.summary

    print("=" * 55)
    print("FINOPS VOICE VAULT - ANALYSIS")
    print("=" * 55)

    print(f"Periodo: {summary.period_start:%Y-%m}")

    print(f"Costo total: ${summary.total_cost:,.2f}")
    print(f"Presupuesto total: ${summary.total_budget:,.2f}")

    print("\nDETECCIONES")

    print(f"Servidores subutilizados: {summary.underutilized_compute}")
    print(f"Discos huerfanos: {summary.orphan_resources}")
    print(f"Anomalias de costos: {summary.cost_anomalies}")
    print(f"Presupuestos excedidos: {summary.budget_exceeded}")

    print(f"Total recomendaciones: {summary.total_recommendations}")

    print("\nAHORRO POTENCIAL")

    print(f"Mensual: ${summary.estimated_monthly_savings:,.2f}")
    print(f"Anual: ${summary.estimated_annual_savings:,.2f}")

    print("\nRESPUESTA JSON")
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
