
from sqlalchemy import Column, Integer, String

from src.db import Base, BaseMixin


class Sport(Base, BaseMixin):
    """Sports table."""
    __tablename__ = "sport"

    id = Column(Integer, primary_key=True)
    name = Column(String)

    def __repr__(self):
        return f"<Sport({self.name})>"

