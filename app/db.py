from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from app.config import get_settings

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def get_connection() -> psycopg.Connection:
    settings = get_settings()
    conn = psycopg.connect(settings.database_url)
    register_vector(conn)
    return conn


def init_db() -> None:
    settings = get_settings()
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

    with psycopg.connect(settings.database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            for migration_path in migration_files:
                sql = migration_path.read_text(encoding="utf-8")
                cur.execute(sql) # type: ignore
        conn.commit()
