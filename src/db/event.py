
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin


class Event(Base, BaseMixin):
    """Events table."""
    __tablename__ = "event"

    id = Column(Integer, primary_key=True)
    start_date = Column(DateTime)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship(
        "Sport",
        backref=backref("events", uselist=True),
        lazy=True,
    )
    league = Column(String)
    name = Column(String)
    team1_id = Column(Integer, ForeignKey("team.id"))
    team2_id = Column(Integer, ForeignKey("team.id"))
    bovada_link = Column(String)
    betonline_link = Column(String)
    betus_link = Column(String)
    everygame_link = Column(String)

    def __repr__(self):
        return f"<Event({self.league}|{self.name})>"
