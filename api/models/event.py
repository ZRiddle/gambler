from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from api.database import Base


class Event(Base):
    __tablename__ = "event"

    id = Column(Integer, primary_key=True)
    start_date = Column(DateTime)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship("Sport", foreign_keys=[sport_id], lazy="joined")
    league = Column(String)
    name = Column(String)
    team1_id = Column(Integer, ForeignKey("team.id"))
    team2_id = Column(Integer, ForeignKey("team.id"))
    bovada_link = Column(String)
    betonline_link = Column(String)
    betus_link = Column(String)
    everygame_link = Column(String)
    nitro_link = Column(String)
    betwhale_link = Column(String)
    sbetting_link = Column(String)
    betnow_link = Column(String)
    global_id = Column(Integer)
    bovada_event_id = Column(String)
    created_at = Column(DateTime)
