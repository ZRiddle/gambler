import os
from pathlib import Path


# Project root is one level up from api/
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Database
DB_PATH = os.environ.get("DB_PATH", str(PROJECT_ROOT / "data" / "bet.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

# CORS
CORS_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# API
API_PREFIX = "/api"
