from pydantic import BaseModel


class LeagueBreakdown(BaseModel):
    league: str
    bet_count: int
    win_rate_pct: float
    roi_pct: float
    total_profit: float
    avg_odds: float


class SportBreakdown(BaseModel):
    sport: str
    sport_id: int
    bet_count: int
    win_rate_pct: float
    roi_pct: float
    total_profit: float
    avg_odds: float
    leagues: list[LeagueBreakdown]
