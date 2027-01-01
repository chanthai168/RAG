from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import app


def test_health_endpoint_returns_200_and_vector_active() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["pgvector"] == "active"


def test_vector_extension_and_tables_exist() -> None:
    with TestClient(app):
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector');"
                )
                row = cur.fetchone()
                assert row is not None
                assert row[0] is True

                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name IN ('documents', 'chunks');
                    """
                )
                tables = {row[0] for row in cur.fetchall()}
                assert tables == {"documents", "chunks"}
