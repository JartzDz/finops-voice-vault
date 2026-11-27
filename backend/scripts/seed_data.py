
import random
from datetime import datetime, timedelta
from uuid import uuid5, NAMESPACE_URL

from app.core.database import supabase


random.seed(42)

PROVIDERS = {
    "AWS": {
        "compute": "Amazon EC2",
        "disk": "Amazon EBS",
        "storage": "Amazon S3",
        "database": "Amazon RDS",
        "region": "us-east-1"
    },
    "Azure": {
        "compute": "Azure Virtual Machines",
        "disk": "Azure Managed Disks",
        "storage": "Azure Blob Storage",
        "database": "Azure SQL Database",
        "region": "eastus"
    }
}

PERIODS = {
    "previous": (
        "2026-10-01T00:00:00+00:00",
        "2026-11-01T00:00:00+00:00"
    ),
    "current": (
        "2026-11-01T00:00:00+00:00",
        "2026-12-01T00:00:00+00:00"
    )
}

CATEGORIES = {
    "compute": "Compute",
    "disk": "Storage",
    "storage": "Storage",
    "database": "Databases"
}

cost_records = []
metric_records = []


def stable_id(value):
    return str(uuid5(NAMESPACE_URL, f"finops-demo:{value}"))


def get_departments():
    response = (
        supabase.table("departments")
        .select("id,name")
        .execute()
    )

    return {
        item["name"]: item["id"]
        for item in response.data
    }


def create_resource(
    department_id,
    provider,
    resource_type,
    resource_name,
    cost,
    period="current",
    cpu=None,
    attached=None
):
    service = PROVIDERS[provider]
    start, end = PERIODS[period]

    resource_id = f"{provider.lower()}-{resource_name}"

    record_id = stable_id(
        f"{resource_id}:{start}"
    )

    cost_records.append({
        "id": record_id,
        "department_id": department_id,
        "provider_name": provider,
        "service_name": service[resource_type],
        "service_category": CATEGORIES[resource_type],
        "resource_id": resource_id,
        "resource_name": resource_name,
        "region_id": service["region"],
        "billing_currency": "USD",
        "billed_cost": round(cost, 2),
        "effective_cost": round(cost, 2),
        "consumed_quantity": None,
        "consumed_unit": None,
        "billing_period_start": start,
        "billing_period_end": end,
        "charge_period_start": start,
        "charge_period_end": end,
        "is_synthetic": True
    })

    # Generar tres observaciones por recurso.
    if cpu is not None or attached is not None:

        for day in [5, 12, 19]:

            observed_at = (
                datetime.fromisoformat(start)
                + timedelta(days=day - 1)
            ).isoformat()

            cpu_value = (
                round(
                    max(0, min(100, cpu + random.uniform(-1, 1))),
                    2
                )
                if cpu is not None
                else None
            )

            metric_records.append({
                "id": stable_id(
                    f"{record_id}:{observed_at}"
                ),
                "cost_usage_id": record_id,
                "cpu_utilization": cpu_value,
                "is_attached": attached,
                "observed_at": observed_at
            })


def generate_data(departments):

    names = [
        "Engineering",
        "Data & AI",
        "Operations",
        "Product"
    ]

    # 1. Consumo normal: 12 recursos, 22 registros.
    # 10 recursos tienen historial y 2 son nuevos.

    for i in range(12):

        provider = "AWS" if i % 2 == 0 else "Azure"
        department = names[i % 4]

        resource_type = [
            "compute",
            "storage",
            "database"
        ][i % 3]

        resource_name = f"normal-{i + 1:02d}"

        cost = round(random.uniform(100, 280), 2)

        cpu = (
            random.uniform(35, 80)
            if resource_type == "compute"
            else None
        )

        if i < 10:
            create_resource(
                departments[department],
                provider,
                resource_type,
                resource_name,
                cost,
                period="previous",
                cpu=cpu
            )

        create_resource(
            departments[department],
            provider,
            resource_type,
            resource_name,
            cost * random.uniform(0.9, 1.1),
            cpu=cpu
        )

    # 2. Ocho servidores subutilizados.

    for i in range(8):

        provider = "AWS" if i % 2 == 0 else "Azure"

        create_resource(
            departments["Engineering"],
            provider,
            "compute",
            f"underutilized-{i + 1:02d}",
            random.uniform(180, 450),
            cpu=random.uniform(2, 7)
        )

    # 3. Seis discos huerfanos.

    for i in range(6):

        provider = "AWS" if i % 2 == 0 else "Azure"

        create_resource(
            departments["Operations"],
            provider,
            "disk",
            f"orphan-disk-{i + 1:02d}",
            random.uniform(40, 120),
            attached=False
        )

    # 4. Dos recursos con anomalias.
    # Dos registros historicos y dos actuales.

    anomalies = [
        ("AWS", "database", "analytics-db", 350, 600),
        ("Azure", "compute", "training-vm", 400, 850)
    ]

    for provider, resource_type, name, old, new in anomalies:

        cpu = 65 if resource_type == "compute" else None

        create_resource(
            departments["Data & AI"],
            provider,
            resource_type,
            name,
            old,
            period="previous",
            cpu=cpu
        )

        create_resource(
            departments["Data & AI"],
            provider,
            resource_type,
            name,
            new,
            cpu=cpu
        )


def main():

    cost_records.clear()
    metric_records.clear()
    random.seed(42)

    departments = get_departments()

    required = {
        "Engineering",
        "Data & AI",
        "Operations",
        "Product"
    }

    if not required.issubset(departments):
        raise RuntimeError("Faltan departamentos en Supabase")

    generate_data(departments)

    assert len(cost_records) == 40

    supabase.table("focus_cost_usage").upsert(
        cost_records,
        on_conflict="id"
    ).execute()

    supabase.table("resource_metrics").upsert(
        metric_records,
        on_conflict="id"
    ).execute()

    print("=" * 45)
    print("FINOPS VOICE VAULT - SEED DATA")
    print("=" * 45)
    print(f"Registros de facturacion: {len(cost_records)}")
    print(f"Metricas generadas: {len(metric_records)}")
    print("Proveedores: AWS y Azure")
    print("Datos insertados correctamente")


if __name__ == "__main__":
    main()
