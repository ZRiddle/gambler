"""Core database functionality."""
import logging

from sqlalchemy import event, inspect
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, scoped_session, sessionmaker, Session

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[36m[DB]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

from src.const import DB_PATH as _SQLITE_DB_FILENAME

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
            if commit:
                session.add(instance)
                session.commit()
            return instance

    def get(self, name, default=Ellipsis):
        for attr, column in inspect(self.__class__).c.items():
            if column.name == name:
                return getattr(self, attr)
        if default is Ellipsis:
            raise KeyError
        else:
            return default

def get_engine():
    """Returns a SQLAlchemy engine."""
    engine = create_engine(f"sqlite:///{_SQLITE_DB_FILENAME}")

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA cache_size=-64000")
        cursor.close()

    return engine


SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=True, bind=get_engine()))


def get_session() -> Session:
    return SessionLocal()
