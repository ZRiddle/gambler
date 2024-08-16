import datetime as dt
from sqlalchemy import Boolean, Column, DateTime, Integer, Float, ForeignKey, String, and_, or_
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin
from src.db.line import Line


class Bet(Base, BaseMixin):
    """Book table."""
    __tablename__ = "bet"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, default=0)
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
    graded_status = Column(String, nullable=True)
    win_amount = Column(Float, default=0.0)
    odds = Column(Integer)
    bet_id = Column(String, nullable=True)
    ref_id = Column(String, nullable=True)
    status = Column(String, default="PENDING")
    max_bet = Column(Float, nullable=True)
    is_winner = Column(Boolean, nullable=True, default=None)
    fail_reason = Column(String, nullable=True)

    created_at = Column(DateTime, default=dt.datetime.utcnow)

    @classmethod
    def get_by_line_id(
        cls,
        session,
        line: Line,
        include_outcome_id: bool = True,
        account_id: int = 0,
    ):
        """Get bet by line id."""
        if include_outcome_id:
            return (
                session.query(cls)
                .join(Line)
                .filter(
                    or_(
                        and_(
                            cls.line_id == line.id,
                            cls.book_id == line.book_id,
                            cls.account_id == account_id,
                        ),
                        and_(
                            cls.book_id == line.book_id,
                            cls.account_id == account_id,
                            Line.outcome_id == line.outcome_id,
                            Line.game_id == line.game_id,
                            Line.market == line.market,
                            Line.period == line.period,
                            Line.event_id == line.event_id,
                            #Line.value == str(line.value),
                        )
                    ),
                    cls.status != "FAIL",
                    cls.book_id == line.book_id,
                    # Filter for things created recently
                    cls.created_at > dt.datetime.utcnow() - dt.timedelta(days=4),
                ).order_by(Line.id.desc()).first()
            )
        return (
            session.query(cls)
            .filter(
                cls.line_id == line.id,
                cls.status != "FAIL",
            ).order_by(Line.id.desc()).first()
        )

    @classmethod
    def get_time_since_last_bet(cls, session, line: Line):
        """Get time since last bet by book."""
        last_bet = (
            session.query(cls)
            .filter(
                cls.book_id == line.book_id,
            )
            .order_by(cls.created_at.desc())
            .first()
        )
        if last_bet:
            return (dt.datetime.utcnow() - last_bet.created_at).total_seconds()
        return 999999

    @classmethod
    def get_scored_bets(cls, session):
        """Get aggregate stats."""
        return session.query(cls).filter(
            cls.is_winner.is_not(None),
            cls.status.in_(["SUCCESS"]),
            cls.alert_id > 0,
        ).all()

    @classmethod
    def get_open_bets(cls, session):
        return session.query(cls).filter(and_(
            cls.status.in_(["SUCCESS"]),
            cls.bet_id.is_not(None),
            cls.is_winner.is_(None),
            # cls.created_at > dt.datetime.utcnow() - dt.timedelta(days=4),
        )).all()

    def __repr__(self):
        market = event_name = book_name = "NA"
        if self.line:
            market = self.line.market
        if self.event:
            event_name = self.event.name
        if self.book:
            book_name = self.book.name
        return (
            f"<Bet({book_name}|"
            f"{event_name}|"
            f"{market}|"
            f"${self.bet_amount:.2f}|{self.odds}|{self.status})>"
        )
