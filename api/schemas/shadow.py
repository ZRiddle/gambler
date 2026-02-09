from pydantic import BaseModel


class StrategyPerformance(BaseModel):
    strategy_name: str
    total_bets: int
    graded_count: int
    wins: int
    losses: int
    win_rate_pct: float
    roi_pct: float
    total_wagered: float
    total_profit: float
    avg_edge_pct: float


class StrategyComparison(BaseModel):
    strategies: list[StrategyPerformance]
