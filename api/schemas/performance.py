from pydantic import BaseModel


class DayProfit(BaseModel):
    date: str
    profit: float


class PerformanceSummary(BaseModel):
    total_profit: float
    total_wagered: float
    roi_pct: float
    win_rate_pct: float
    total_bets: int
    wins: int
    losses: int
    current_streak: int
    best_day: DayProfit
    worst_day: DayProfit
    avg_odds: float
    avg_bet_size: float


class ProfitCurvePoint(BaseModel):
    date: str
    cumulative_profit: float
    daily_profit: float
    daily_roi: float
    bet_count: int
