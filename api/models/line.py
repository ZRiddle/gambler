from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from api.database import Base


class Line(Base):
    __tablename__ = "line"

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("book.id"))
    book = relationship("Book", foreign_keys=[book_id], lazy="joined")
    event_id = Column(Integer, ForeignKey("event.id"))
    period = Column(String)
    market = Column(String)
    name = Column(String)
    last_odds = Column(Integer)
    value = Column(String)
    has_draw_line = Column(Boolean)
    game_id = Column(String)
    outcome_id = Column(String)
    price_id = Column(String)
    max_bet = Column(Float)
    created_at = Column(DateTime)
