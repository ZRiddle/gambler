import datetime as dt
from sqlalchemy import Column, Integer, String, DateTime

from src.db import Base, BaseMixin


class Book(Base, BaseMixin):
    """Book table."""
    __tablename__ = "book"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    created_at = Column(DateTime, default=dt.datetime.now)

    @classmethod
    def get(cls, session, name: str):
        book = session.query(cls).filter_by(name=name).first()
        if not book:
            raise ValueError(f"Book {name} does not exist")
        return book

    @classmethod
    def get_id_by_name(cls, session, name: str):
        book = cls.get(session, name)
        return book.id

    def __repr__(self):
        return f"<Book({self.name})>"
