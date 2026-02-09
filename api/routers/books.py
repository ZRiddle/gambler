from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.database import get_db
from api.schemas.books import BookStatus
from api.services.books import get_book_status

router = APIRouter(prefix="/api/books", tags=["books"])


@router.get("/status", response_model=list[BookStatus])
def books_status(db: Session = Depends(get_db)):
    return get_book_status(db)
