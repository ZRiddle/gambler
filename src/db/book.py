
from sqlalchemy import Boolean, Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin


class Book(Base, BaseMixin):
    """Book table."""
    __tablename__ = "book"

    id = Column(Integer, primary_key=True)
    name = Column(String)


    def __repr__(self):
        return f"<Line({self.name})>"
