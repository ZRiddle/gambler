from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class ActiveBet(BaseModel):
    id: int
    book_name: str
    book_id: int
    event_name: str
    league: str
    sport: str
    market: str
    period: str
    line_name: str
    odds: int
    bet_amount: float
    to_win: float
    status: str
    created_at: datetime
    event_start: Optional[datetime] = None
    edge_pct: Optional[float] = None

    model_config = {"from_attributes": True}


class BetHistory(BaseModel):
    id: int
    book_name: str
    book_id: int
    event_name: str
    league: str
    sport: str
    market: str
    period: str
    line_name: str
    odds: int
    bet_amount: float
    to_win: float
    win_amount: float
    is_winner: Optional[bool] = None
    graded_status: Optional[str] = None
    profit: float
    created_at: datetime
    closing_odds: Optional[float] = None
    clv_captured: bool = False

    model_config = {"from_attributes": True}


class BetHistoryResponse(BaseModel):
    items: list[BetHistory]
    total: int
    limit: int
    offset: int
