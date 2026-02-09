from fastapi import APIRouter

from api.schemas.ml import MLPerformanceResponse, RetrainResponse
from api.services.ml import get_ml_performance, trigger_retrain

router = APIRouter(prefix="/api/ml", tags=["ml"])


@router.get("/performance", response_model=MLPerformanceResponse)
def ml_performance():
    return get_ml_performance()


@router.post("/retrain", response_model=RetrainResponse)
def ml_retrain():
    return trigger_retrain()
