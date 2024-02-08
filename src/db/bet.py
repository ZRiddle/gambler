
from sqlalchemy import Boolean, Column, Integer, Float, ForeignKey
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin


class Bet(Base, BaseMixin):
    """Book table."""
    __tablename__ = "bet"

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("book.id"))
    book = relationship("Book", backref=backref("bets", uselist=True), lazy=True)
    event_id = Column(Integer, ForeignKey("event.id"))
    event = relationship("Event", backref=backref("bets", uselist=True), lazy=True)
    line_id = Column(Integer, ForeignKey("line.id"))
    line = relationship("Line", backref=backref("bets", uselist=False), lazy=True)
    alert_id = Column(Integer, ForeignKey("pod_alert.id"), nullable=True)
    alert = relationship("PodAlert", backref=backref("bets", uselist=True), lazy=True)
    bet_amount = Column(Float)
    to_win = Column(Float)
    odds = Column(Integer)
    is_winner = Column(Boolean, nullable=True, default=None)

    def __repr__(self):
        return (
            f"<Bet({self.book.name}|"
            f"{self.event.name}|"
            f"{self.line.market}|"
            f"{self.bet_amount} @ {self.odds})>"
        )
