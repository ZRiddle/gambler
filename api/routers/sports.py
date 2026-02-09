from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.database import get_db
from api.schemas.sports import SportBreakdown
from api.services.sports import get_sport_breakdown

router = APIRouter(prefix="/api/sports", tags=["sports"])


@router.get("/breakdown", response_model=list[SportBreakdown])
def sports_breakdown(db: Session = Depends(get_db)):
    return get_sport_breakdown(db)
