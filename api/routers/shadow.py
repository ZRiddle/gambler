from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.database import get_db
from api.schemas.shadow import StrategyPerformance, StrategyComparison
from api.services.shadow import get_strategies, get_strategy_comparison

router = APIRouter(prefix="/api/shadow", tags=["shadow"])


@router.get("/strategies", response_model=list[StrategyPerformance])
def shadow_strategies(db: Session = Depends(get_db)):
    return get_strategies(db)


@router.get("/compare", response_model=StrategyComparison)
def shadow_compare(
    strategies: list[str] = Query(default=[]),
    sport: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    results = get_strategy_comparison(db, strategies or None, sport, market, date_from, date_to)
    return {"strategies": results}
