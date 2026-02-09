from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.database import get_db
from api.schemas.clv import CLVAnalysis
from api.services.clv import get_clv_analysis

router = APIRouter(prefix="/api/clv", tags=["clv"])


@router.get("/analysis", response_model=CLVAnalysis)
def clv_analysis(
    sport: Optional[str] = None,
    book: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    return get_clv_analysis(db, sport, book, market, date_from, date_to)
