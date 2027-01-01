import psycopg


def check_db_and_vector(conn: psycopg.Connection) -> tuple[bool, bool]:
    with conn.cursor() as cur:
        cur.execute("SELECT 1;")
        db_ok = cur.fetchone() == (1,)
        cur.execute("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector');")
        row = cur.fetchone()
        vector_active = bool(row and row[0])
    return db_ok, vector_active
