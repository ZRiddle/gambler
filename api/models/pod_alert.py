from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from api.database import Base


class PodAlert(Base):
    __tablename__ = "pod_alert"

    id = Column(Integer, primary_key=True)
    pod_id = Column(String)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship("Sport", foreign_keys=[sport_id], lazy="joined")
    timestamp = Column(Integer)
    game_start_timestamp = Column(Integer)
    time_to_game_seconds = Column(Integer)
    league = Column(String)
    event_name = Column(String)
    perc_change = Column(Float)
    change_from = Column(Integer)
    change_to = Column(Integer)
    period = Column(String)
    market = Column(String)
    points = Column(String)
    outcome = Column(String)
    no_vig_price = Column(Integer)
    pod_event_id = Column(Integer)
    bet_limit = Column(Integer)
    created_at = Column(DateTime)
