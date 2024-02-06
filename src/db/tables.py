
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship, backref

from src.db import Base


class Sport(Base):
    """Sports table."""
    __tablename__ = "sport"

    id = Column(Integer, primary_key=True)
    name = Column(String)

    def __repr__(self):
        return f"<Sport(name={self.name})>"


class Team(Base):
    """Teams table."""
    __tablename__ = "team"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship("Sport", backref=backref("teams", uselist=True))

    def __repr__(self):
        return f"<Team(name={self.name})>"


class Event(Base):
    """Events table."""
    __tablename__ = "event"

    id = Column(Integer, primary_key=True)
    start_date = Column(DateTime)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship("Sport", backref=backref("events", uselist=True))
    league = Column(String)
    name = Column(String)
    team1_id = Column(Integer, ForeignKey("team.id"))
    team1 = relationship("Team", backref=backref("events", uselist=True))
    team2_id = Column(Integer, ForeignKey("team.id"))
    team2 = relationship("Team", backref=backref("events", uselist=True))

    def __repr__(self):
        return f"<Event(start_date={self.start_date})>"


class Line(Base):
    """Lines table."""
    __tablename__ = "line"

    id = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey("event.id"))
    event = relationship("Event", backref=backref("lines", uselist=True))
    name = Column(String)
    odds = Column(Integer)
    value = Column(String)
    has_draw_line = Column(Integer)

    def __repr__(self):
        return f"<Line(name={self.name})>"
