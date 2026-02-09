from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class BookStatus(BaseModel):
    id: int
    name: str
    bet_count: int
    win_count: int
    loss_count: int
    total_wagered: float
    total_profit: float
    roi_pct: float
    win_rate_pct: float
    heat_level: float
    is_limited: bool
    last_bet_at: Optional[datetime] = None
