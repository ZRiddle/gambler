from sqlalchemy import Column, Integer, String, DateTime
from api.database import Base


class Book(Base):
    __tablename__ = "book"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    created_at = Column(DateTime)
