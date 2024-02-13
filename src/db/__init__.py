import logging

from src.db.core import *

from src.db.bet import Bet
from src.db.book import Book
from src.db.event import Event
from src.db.line import Line
from src.db.sport import Sport
from src.db.team import Team
from src.db.pod_alert import PodAlert

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[36m[DB]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

_ALL_BOOKS = [
    "Bovada",
    "BetUS",
    "BetOnline",
    "EveryGame",
]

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
        all_books = [s.name for s in session.query(Book).all()]
        for sp in _ALL_SPORTS:
            if sport not in all_sports:
                session.add(Sport(name=sp))
        for bk in _ALL_BOOKS:
            if bk not in all_books:
                session.add(Book(name=bk))

        session.commit()
    print("Initialized db")
