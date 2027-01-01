from app.db import get_connection
from app.repositories.health_repository import check_db_and_vector


def get_health_status() -> dict[str, str]:
    with get_connection() as conn:
        db_ok, vector_active = check_db_and_vector(conn)
    if not db_ok:
        raise RuntimeError("Database connectivity check failed.")
    return {
        "status": "ok",
        "database": "connected",
        "pgvector": "active" if vector_active else "inactive",
    }
