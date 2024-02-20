import logging
from sqlalchemy import and_

from src.db import get_session, Event, Line

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter(
    '%(asctime)s \x1b[96m[MatchBet]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)


session = get_session()
last_lines = (
    session.query(Line)
    .join(Event)
    .filter(and_(
        Event.bovada_link.isnot(None),
        Event.everygame_link.isnot(None),
    ))
    .order_by(Event.id.desc())
    .limit(10).all()
)
events = [ll.event for ll in last_lines]