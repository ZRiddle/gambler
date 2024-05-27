import datetime as dt
from sqlalchemy import Column, DateTime, Integer, String

from tools.db import Base, BaseMixin


class Sport(Base, BaseMixin):
    """Sports table."""
    __tablename__ = "sport"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    created_at = Column(DateTime, default=dt.datetime.utcnow)

    def __repr__(self):
        return f"<Sport({self.name})>"

