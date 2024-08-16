
from sqlalchemy import text

from src.db import get_session, logger

# New Columns to add
# Should be table name, col name, col type
_NEW_COLS = [
    ("line", "max_bet", "FLOAT"),
    ("event", "busr_link", "TEXT"),
    ("event", "bw_id", "TEXT"),
    ("bet", "max_bet", "FLOAT"),
]


def update_db():
    """Add missing columns on tables."""
    for table_name, col_name, col_type in _NEW_COLS:
        _update_db(table_name, col_name, col_type)
    logger.info(f"DB up to date.")


def _update_db(table_name: str, col_name: str, col_type: str):
    with get_session() as session:
        line_columns = session.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
        line_columns = [col[1] for col in line_columns]
        if col_name not in line_columns:
            logger.info(f"Adding column '{col_name}' to table '{table_name}'.")
            session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
            session.commit()

