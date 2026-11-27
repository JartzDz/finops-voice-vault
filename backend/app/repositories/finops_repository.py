
from app.core.database import supabase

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
