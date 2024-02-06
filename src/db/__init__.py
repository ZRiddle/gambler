from src.db.core import *

from src.db.tables import Sport, Team, Event, Line

with DBSession() as db:
    Base.metadata.create_all(db.engine)