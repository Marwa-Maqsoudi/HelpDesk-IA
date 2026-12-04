"""Tenant and platform analytics with privacy-preserving download endpoints."""
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response

from app.controllers.subscription_controller import Actor, Database
from app.schemas.statistics import OrganizationStatistics, PersonalStatistics, PlatformStatistics
from app.services.statistics_export import export_statistics, payment_receipt
from app.services.statistics_service import StatisticsService, receipt_data
from app.services.subscription_service import now_utc, problem


router = APIRouter(tags=["Statistics"])
RecentLimit = Annotated[int, Query(ge=1, le=25)]
Tenant = Annotated[int, Path(gt=0)]
Payment = Annotated[int, Path(gt=0)]
ExportFormat = Literal["csv", "pdf"]
Download = {200: {"content": {"application/pdf": {}, "text/csv": {}}}}


def statistics(db: Database, start: date | None = None, end: date | None = None):
    end = end or now_utc().date() + timedelta(days=1)
    if start is None:
        start = max(date.min, end - timedelta(days=min(30, (end - date.min).days)))
    if not 1 <= (end - start).days <= 366:
        raise problem("invalid_statistics_window", "Choisissez une période de 1 à 366 jours.", 422)
    return StatisticsService(db, start, end)


Analytics = Annotated[StatisticsService, Depends(statistics)]


def require_platform(actor):
    if not actor.is_platform_admin:
        raise problem("statistics_forbidden", "Accès réservé à l’administration de plateforme.", 403)


@router.get("/organizations/{organization_id}/statistics", response_model=OrganizationStatistics)
def organization_statistics(organization_id: Tenant, actor: Actor, service: Analytics, limit: RecentLimit = 10):
    return service.organization(organization_id, actor.id, limit)


@router.get("/me/ticket-statistics", response_model=PersonalStatistics)
def personal_statistics(actor: Actor, service: Analytics, organization_id: Annotated[int, Query(gt=0)],
                        limit: RecentLimit = 10):
    return service.personal(organization_id, actor.id, limit)


@router.get("/admin/statistics", response_model=PlatformStatistics)
def platform_statistics(actor: Actor, service: Analytics):
    require_platform(actor)
    return service.platform()


@router.get("/organizations/{organization_id}/exports/{format}", response_class=Response, responses=Download)
def organization_export(organization_id: Tenant, format: ExportFormat, actor: Actor, service: Analytics,
                        limit: RecentLimit = 10):
    data = service.organization(organization_id, actor.id, limit, export=True)
    service.db.rollback()
    return export_statistics(data, format, "Statistiques de l’organisation", f"Organisation {organization_id}",
                             f"statistiques-organisation-{organization_id}")


@router.get("/admin/exports/{format}", response_class=Response, responses=Download)
def platform_export(format: ExportFormat, actor: Actor, service: Analytics):
    require_platform(actor)
    data = service.platform()
    service.db.rollback()
    return export_statistics(data, format, "Statistiques de plateforme", "Plateforme",
                             "statistiques-plateforme")


@router.get("/organizations/{organization_id}/subscription/payments/{payment_id}/receipt",
            response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def receipt(organization_id: Tenant, payment_id: Payment, db: Database, actor: Actor):
    data = receipt_data(db, organization_id, actor.id, payment_id)
    db.rollback()
    return payment_receipt(data, payment_id)
