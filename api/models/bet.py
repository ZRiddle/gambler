from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from api.database import Base


class Bet(Base):
    __tablename__ = "bet"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer)
    book_id = Column(Integer, ForeignKey("book.id"))
    book = relationship("Book", foreign_keys=[book_id], lazy="joined")
    event_id = Column(Integer, ForeignKey("event.id"))
    event = relationship("Event", foreign_keys=[event_id], lazy="joined")
    line_id = Column(Integer, ForeignKey("line.id"))
    line = relationship("Line", foreign_keys=[line_id], lazy="joined")
    alert_id = Column(Integer, ForeignKey("pod_alert.id"))
    alert = relationship("PodAlert", foreign_keys=[alert_id], lazy="joined")
    bet_amount = Column(Float)
    to_win = Column(Float)
    graded_status = Column(String)
    win_amount = Column(Float)
    odds = Column(Integer)
    bet_id = Column(String)
    ref_id = Column(String)
    status = Column(String)
    is_winner = Column(Boolean)
    fail_reason = Column(String)
    created_at = Column(DateTime)
    closing_odds = Column(Float)
    closing_timestamp = Column(Integer)
    clv_captured = Column(Boolean)
