from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.database import get_db
from api.schemas.performance import PerformanceSummary, ProfitCurvePoint
from api.services.performance import get_summary, get_profit_curve

router = APIRouter(prefix="/api/performance", tags=["performance"])


@router.get("/summary", response_model=PerformanceSummary)
def performance_summary(
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sport: Optional[str] = None,
    book: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return get_summary(db, date_from, date_to, sport, book)


@router.get("/curve", response_model=list[ProfitCurvePoint])
def profit_curve(
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sport: Optional[str] = None,
    book: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return get_profit_curve(db, date_from, date_to, sport, book)
