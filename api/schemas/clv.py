from pydantic import BaseModel


class CLVSegment(BaseModel):
    name: str
    avg_clv: float
    capture_rate: float
    count: int


class CLVTimePoint(BaseModel):
    date: str
    avg_clv: float
    capture_rate: float
    count: int


class CLVAnalysis(BaseModel):
    avg_clv_pct: float
    clv_capture_rate: float
    total_bets_with_closing: int
    by_sport: list[CLVSegment]
    by_book: list[CLVSegment]
    by_market: list[CLVSegment]
    time_series: list[CLVTimePoint]
