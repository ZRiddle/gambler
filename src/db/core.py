"""Core database functionality."""

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

_SQLITE_DB_FILENAME = "bet.db"

Base = declarative_base()


class BaseMixin:
    """Base mixin for all models."""

    @classmethod
    def get_or_create(cls, session, commit: bool = False, **kwargs):
        instance = session.query(cls).filter_by(**kwargs).first()
        if instance:
            return instance
        else:
            instance = cls(**kwargs)
            session.add(instance)
            if commit:
                session.commit()
            return instance



def get_engine():
    """Returns a SQLAlchemy engine."""
    return create_engine(f"sqlite:///{_SQLITE_DB_FILENAME}")


SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=get_engine()))


def get_session():
    return SessionLocal()
