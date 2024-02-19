import datetime as dt
from sqlalchemy import Boolean, Column, DateTime, Integer, Float, ForeignKey, String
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
    bet_id = Column(String, nullable=True)
    ref_id = Column(String, nullable=True)
    status = Column(String, default="PENDING")
    is_winner = Column(Boolean, nullable=True, default=None)

    created_at = Column(DateTime, default=dt.datetime.now())

    @classmethod
    def get_by_line_id(cls, session, line_id):
        """Get bet by line id."""
        return session.query(cls).filter(
            cls.line_id == line_id,
            cls.status != "FAIL",
        ).first()

    @classmethod
    def get_scored_bets(cls, session):
        """Get aggregate stats."""
        return session.query(cls).filter(cls.is_winner.is_not(None)).all()

    def __repr__(self):
        return (
            f"<Bet({self.book.name}|"
            f"{self.event.name}|"
            f"{self.line.market}|"
            f"${self.bet_amount:.2f}|{self.odds}|{self.status})>"
        )
