
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Query, Depends, HTTPException

from app.api.dependencies import require_admin_key
from app.services.finops.engine import FinOpsEngine
from app.services.finops.queries import FinOpsQueries

from app.schemas.finops import (
    AnalyzeResponse,
    FinOpsSummary,
    CostsResponse,
    DepartmentsResponse,
    RecommendationsResponse,
    RecommendationType,
    RecommendationStatus,
    Severity,
    SimulationRequest,
    SimulationResponse
)

from app.services.finops.simulation import FinOpsSimulation

router = APIRouter()


def get_period(
    year: int = Query(default=2026, ge=2000, le=2100),
    month: int = Query(default=11, ge=1, le=12)
) -> datetime:

    return datetime(
        year,
        month,
        1,
        tzinfo=timezone.utc
    )


@router.get(
    "/dashboard",
    response_model=FinOpsSummary
)
def get_dashboard(
    period_start: datetime = Depends(get_period)
):

    engine = FinOpsEngine()

    return engine.analyze(period_start).summary


@router.get(
    "/costs",
    response_model=CostsResponse
)
def get_costs(
    period_start: datetime = Depends(get_period),
    provider: str | None = Query(default=None),
    department_id: UUID | None = Query(default=None)
):

    service = FinOpsQueries()

    return service.get_costs(
        period_start=period_start,
        provider=provider,
        department_id=department_id
    )


@router.get(
    "/departments",
    response_model=DepartmentsResponse
)
def get_departments(
    period_start: datetime = Depends(get_period)
):

    service = FinOpsQueries()

    return service.get_departments(period_start)


@router.get(
    "/recommendations",
    response_model=RecommendationsResponse
)
def get_recommendations(
    period_start: datetime = Depends(get_period),
    recommendation_type: RecommendationType | None = Query(
        default=None
    ),
    severity: Severity | None = Query(default=None),
    status: RecommendationStatus | None = Query(default=None),
    department_id: UUID | None = Query(default=None)
):

    service = FinOpsQueries()

    return service.get_recommendations(
        period_start=period_start,
        recommendation_type=recommendation_type,
        severity=severity,
        status=status,
        department_id=department_id
    )


@router.post(
    "/simulate",
    response_model=SimulationResponse,
    summary="Simulate cloud cost optimization"
)
def simulate_costs(request: SimulationRequest):

    service = FinOpsSimulation()

    try:

        return service.simulate(request)

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error


@router.post("/analyze", response_model=AnalyzeResponse, dependencies=[Depends(require_admin_key)])
def analyze(period_start: datetime = Depends(get_period)):
    analysis, saved = FinOpsEngine().analyze_and_save(period_start)
    return AnalyzeResponse(summary=analysis.summary, persisted_count=len(saved), recommendations=saved)
