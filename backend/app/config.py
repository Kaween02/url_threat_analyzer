"""Application settings, loaded once at import time."""

import os
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()
_IN_DOCKER = Path("/.dockerenv").exists()


def _default_database_url() -> str:
    if _IN_DOCKER:
        return (
            "postgresql+psycopg://url_analyzer:replace-this-password"
            "@db:5432/url_threat_analyzer"
        )
    return "sqlite:///" + (_ROOT / "backend" / "local.db").as_posix()


# An explicit DATABASE_URL always wins, on the host and in Docker.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or _default_database_url()

JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
if not JWT_SECRET:
    if ENVIRONMENT == "production":
        raise RuntimeError("JWT_SECRET must be set when ENVIRONMENT=production.")
    JWT_SECRET = "dev-only-change-me-before-deploying"
elif ENVIRONMENT == "production" and len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters in production.")

JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

RATE_LIMIT_ENABLED = (
    os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower()
    not in {"0", "false", "no"}
    and ENVIRONMENT != "test"
)
