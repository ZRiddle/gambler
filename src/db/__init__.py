from src.db.core import *

from src.db.event import Event
from src.db.line import Line
from src.db.sport import Sport
from src.db.team import Team

_ALL_SPORTS = [
    "Soccer",
    "Tennis",
    "Basketball",
    "Hockey",
    "Volleyball",
    "Handball",
    "Football",
    "MMA",
    "Baseball",
    "Table Tennis",
    "Rugby Union",
    "Boxing",
    "Bowling",
    "Cricket",
    "Darts",
    "Esports",
    "Golf",
    "Snooker",
    "Politics",
]


def init_db():
    Base.metadata.create_all(bind=get_engine())
    with get_session() as session:
        all_sports = [s.name for s in session.query(Sport).all()]
        for sport in _ALL_SPORTS:
            if sport not in all_sports:
                session.add(Sport(name=sport))
        session.commit()
