
from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin


class Team(Base, BaseMixin):
    """Teams table."""
    __tablename__ = "team"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship(
        "Sport",
        backref=backref("teams", uselist=True),
        lazy=True,
    )

    def __repr__(self):
        return f"<Team({self.name})>"
