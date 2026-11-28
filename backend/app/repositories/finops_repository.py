
from app.core.database import supabase

from datetime import datetime, timezone

from app.schemas.finops import RecommendationCreate

from app.schemas.finops import (
    Department,
    CostRecord,
    ResourceMetric,
    Recommendation
)


class FinOpsRepository:

    def get_departments(self) -> list[Department]:

        response = (
            supabase.table("departments")
            .select("*")
            .execute()
        )

        return [
            Department.model_validate(item)
            for item in response.data
        ]

    def get_cost_records(self) -> list[CostRecord]:

        response = (
            supabase.table("focus_cost_usage")
            .select("*")
            .eq("is_synthetic", True)
            .order("charge_period_start")
            .execute()
        )

        return [
            CostRecord.model_validate(item)
            for item in response.data
        ]

    def get_resource_metrics(self) -> list[ResourceMetric]:

        response = (
            supabase.table("resource_metrics")
            .select("*")
            .order("observed_at")
            .execute()
        )

        return [
            ResourceMetric.model_validate(item)
            for item in response.data
        ]

    def get_recommendations(self) -> list[Recommendation]:

        response = (
            supabase.table("recommendations")
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )

        return [
            Recommendation.model_validate(item)
            for item in response.data
        ]


    def build_deduplication_key(
        self,
        recommendation: RecommendationCreate,
        period_start: datetime
    ) -> str:

        period = period_start.astimezone(
            timezone.utc
        ).strftime("%Y-%m")

        resource = (
            str(recommendation.cost_usage_id)
            if recommendation.cost_usage_id is not None
            else "department"
        )

        return (
            f"{period}:"
            f"{recommendation.department_id}:"
            f"{recommendation.recommendation_type.value}:"
            f"{resource}"
        )

    def save_recommendations(
        self,
        recommendations: list[RecommendationCreate],
        period_start: datetime
    ) -> list[Recommendation]:

        if not recommendations:
            return []

        records = []

        for recommendation in recommendations:

            record = recommendation.model_dump(
                mode="json"
            )

            record["period_start"] = (
                period_start.isoformat()
            )

            record["deduplication_key"] = (
                self.build_deduplication_key(
                    recommendation,
                    period_start
                )
            )

            records.append(record)

        # Insertar solamente recomendaciones nuevas.
        supabase.table("recommendations").upsert(
            records,
            on_conflict="deduplication_key",
            ignore_duplicates=True
        ).execute()

        keys = [
            record["deduplication_key"]
            for record in records
        ]

        # Recuperar recomendaciones persistidas.
        response = (
            supabase.table("recommendations")
            .select("*")
            .in_("deduplication_key", keys)
            .execute()
        )

        return [
            Recommendation.model_validate(item)
            for item in response.data
        ]
