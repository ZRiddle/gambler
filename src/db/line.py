import datetime as dt
from sqlalchemy import Boolean, DateTime, Column, Float, Integer, String, ForeignKey
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin


class Line(Base, BaseMixin):
    """Lines table."""
    __tablename__ = "line"

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("book.id"))
    book = relationship(
        "Book",
        backref=backref("lines", uselist=True),
        lazy=True,
    )
    event_id = Column(Integer, ForeignKey("event.id"))
    event = relationship(
        "Event",
        backref=backref("lines", uselist=True),
        lazy=True,
    )
    period = Column(String, default="game")
    market = Column(String)
    name = Column(String)
    last_odds = Column(Integer)
    value = Column(String, default="0")
    has_draw_line = Column(Boolean, default=False)
    game_id = Column(String, nullable=True)
    outcome_id = Column(String, nullable=True)
    price_id = Column(String, nullable=True)
    max_bet = Column(Float, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    max_bet = Column(Float, nullable=True)

    @property
    def value_float(self) -> float:
        """Get value as float."""
        try:
            return float(self.value)
        except ValueError:
            return 0.0

    def get_event_link(self):
        """Get event link."""
        book_name = self.book.name.lower()
        return self.event.get(f'{book_name}_link')

    def __repr__(self):
        event_name = self.event_id
        id_str = ""
        if self.event:
            event_name = self.event.name
        if self.id:
            id_str = f"{self.id}|"
        return (
            f"<Line({id_str}{event_name}|{self.period}|{self.market}|"
            f"{self.name}|{self.value}|{self.last_odds}|{self.has_draw_line}|{self.game_id})>"
        )
