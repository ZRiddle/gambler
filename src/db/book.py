
from sqlalchemy import Column, Integer, String

from src.db import Base, BaseMixin


class Book(Base, BaseMixin):
    """Book table."""
    __tablename__ = "book"

    id = Column(Integer, primary_key=True)
    name = Column(String)

    @classmethod
    def get(cls, session, name: str):
        book = session.query(cls).filter_by(name=name).first()
        if not book:
            raise ValueError(f"Book {name} does not exist")
        return book

    def __repr__(self):
        return f"<Book({self.name})>"
