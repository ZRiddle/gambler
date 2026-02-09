from sqlalchemy import Column, Integer, String, DateTime
from api.database import Base


class Sport(Base):
    __tablename__ = "sport"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    created_at = Column(DateTime)
