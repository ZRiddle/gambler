
from sqlalchemy import Boolean, Column, Integer, String, ForeignKey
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
    value = Column(String)
    has_draw_line = Column(Boolean, default=False)

    def __repr__(self):
        return f"<Line({self.event_id}|{self.market}|{self.name})>"
