from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from api.database import Base


class Team(Base):
    __tablename__ = "team"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    created_at = Column(DateTime)
