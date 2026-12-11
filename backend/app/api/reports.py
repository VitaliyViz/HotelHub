from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.catalog import reject_unknown
from app.api.dependencies import get_session, require_administrator
from app.domain.reports import (CategoryPopularityReportGenerator, MonthlyRevenueReportGenerator,
                                OccupancyReportGenerator, ReportPeriod, ReturningCustomersReportGenerator)
from app.infrastructure.report_repository import ReportRepository

router = APIRouter(prefix="/admin/reports", tags=["administration"], dependencies=[Depends(require_administrator)])


def generate(generator, start, end, request, session):
    reject_unknown(request, {"start", "end"})
    try:
        start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
        if start_date.isoformat() != start or end_date.isoformat() != end:
            raise ValueError()
    except ValueError:
        raise HTTPException(400, detail={"code": "validation_error", "message": "Invalid report date"}) from None
    if end_date <= start_date:
        raise HTTPException(422, detail={"code": "validation_error", "message": "End must be later than start"})
    return generator(ReportRepository(session.get_bind())).generate(ReportPeriod(start_date, end_date))


@router.get("/occupancy")
def occupancy(request: Request, start: str, end: str, session: Session = Depends(get_session)):
    return generate(OccupancyReportGenerator, start, end, request, session)


@router.get("/monthly-revenue")
def monthly_revenue(request: Request, start: str, end: str, session: Session = Depends(get_session)):
    return generate(MonthlyRevenueReportGenerator, start, end, request, session)


@router.get("/category-popularity")
def category_popularity(request: Request, start: str, end: str, session: Session = Depends(get_session)):
    return generate(CategoryPopularityReportGenerator, start, end, request, session)


@router.get("/returning-customers")
def returning_customers(request: Request, start: str, end: str, session: Session = Depends(get_session)):
    return generate(ReturningCustomersReportGenerator, start, end, request, session)
