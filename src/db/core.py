"""Core database functionality."""
from contextlib import contextmanager

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

_SQLITE_DB_FILENAME = "bet.db"

Base = declarative_base()

class DBSession:
    """A context manager for database sessions."""
    def __init__(self):
        self.engine = None
        self.connection = None
        self.db_session = None
    def __enter__(self) -> "DBSession":
        """ Creates a context with an open SQLAlchemy session."""
        self.engine = create_engine(f"sqlite:///{_SQLITE_DB_FILENAME}", convert_unicode=True)
        self.connection = self.engine.connect()
        self.db_session = scoped_session(sessionmaker(autocommit=False, autoflush=True, bind=self.engine))
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Closes the session."""
        self.db_session.close()
        self.connection.close()

