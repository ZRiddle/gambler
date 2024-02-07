"""Core database functionality."""

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker, Session

from src.bet import logger

_SQLITE_DB_FILENAME = "bet.db"

Base = declarative_base()


class BaseMixin:
    """Base mixin for all models."""

    @classmethod
    def get_or_create(cls, session, commit: bool = False, verbose: bool = False, **kwargs):
        """Get or create a model instance.

        Args:
            session: SQLAlchemy session
            commit: Whether to commit the session
            verbose: Whether to print verbose output
            **kwargs: Model attributes
        """
        instance = session.query(cls).filter_by(**kwargs).first()
        if instance:
            return instance
        else:
            if verbose:
                logger.info(f"Creating new {cls.__name__} with {kwargs}")
            instance = cls(**kwargs)
            session.add(instance)
            if commit:
                session.commit()
            return instance


def get_engine():
    """Returns a SQLAlchemy engine."""
    return create_engine(f"sqlite:///{_SQLITE_DB_FILENAME}")


SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=True, bind=get_engine()))


def get_session() -> Session:
    return SessionLocal()
