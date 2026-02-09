from typing import Optional, Any
from datetime import datetime
from pydantic import BaseModel


class FeatureImportance(BaseModel):
    feature: str
    importance: float


class WalkForwardFold(BaseModel):
    fold: int
    roi: float
    win_rate: float
    log_loss: float
    profit: float
    n_bets: int


class WalkForwardMetrics(BaseModel):
    folds: list[WalkForwardFold]
    mean_roi: float
    mean_win_rate: float


class MLModelPerformance(BaseModel):
    model_name: str
    status: str
    last_trained: Optional[datetime] = None
    n_training_samples: int
    walk_forward_metrics: Optional[WalkForwardMetrics] = None
    feature_importance: list[FeatureImportance]
    params: dict[str, Any] = {}


class MLPerformanceResponse(BaseModel):
    models: list[MLModelPerformance]
    overall_mean_roi: float
    overall_mean_win_rate: float


class RetrainSummary(BaseModel):
    n_samples: int
    best_roi: float
    best_params: dict[str, Any] = {}


class RetrainResponse(BaseModel):
    status: str
    duration_seconds: Optional[float] = None
    models_trained: list[str] = []
    summary: dict[str, RetrainSummary] = {}
    message: str = ""
