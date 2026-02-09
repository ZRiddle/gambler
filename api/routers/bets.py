from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.database import get_db
from api.schemas.bets import ActiveBet, BetHistoryResponse
from api.services.bets import get_active_bets, get_bet_history

router = APIRouter(prefix="/api/bets", tags=["bets"])


@router.get("/active", response_model=list[ActiveBet])
def active_bets(db: Session = Depends(get_db)):
    return get_active_bets(db)


@router.get("/history", response_model=BetHistoryResponse)
def bet_history(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    sport: Optional[str] = None,
    book: Optional[str] = None,
    market: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    is_winner: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    return get_bet_history(db, limit, offset, sport, book, market, date_from, date_to, is_winner)
