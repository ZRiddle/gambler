from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from api.database import Base


class ShadowBet(Base):
    __tablename__ = "shadow_bet"

    id = Column(Integer, primary_key=True)
    alert_id = Column(Integer, ForeignKey("pod_alert.id"))
    strategy_name = Column(String)
    sport = Column(String)
    league = Column(String)
    event_name = Column(String)
    market = Column(String)
    outcome = Column(String)
    points = Column(String)
    bet_odds = Column(Integer)
    no_vig_price = Column(Integer)
    edge_pct = Column(Float)
    hypothetical_amount = Column(Float)
    game_start_timestamp = Column(Integer)
    is_graded = Column(Boolean)
    is_winner = Column(Boolean)
    result_score = Column(String)
    graded_at = Column(DateTime)
    hypothetical_profit = Column(Float)
    created_at = Column(DateTime)
    closing_odds = Column(Float)
    clv_pct = Column(Float)
