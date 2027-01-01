import psycopg
from psycopg.types.json import Jsonb

from app.services.chunker import TextChunk


def get_document_by_hash(conn: psycopg.Connection, content_hash: str) -> int | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM documents WHERE content_hash = %s;",
            (content_hash,),
        )
        row = cur.fetchone()
    return int(row[0]) if row is not None else None


def create_document_with_chunks(
    conn: psycopg.Connection,
    filename: str,
    content_hash: str,
    chunks: list[TextChunk],
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO documents (filename, content_hash)
            VALUES (%s, %s)
            RETURNING id;
            """,
            (filename, content_hash),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("Failed to insert document row.")
        document_id = int(row[0])

        if chunks:
            cur.executemany(
                """
                INSERT INTO chunks (document_id, chunk_index, content, metadata, embedding)
                VALUES (%s, %s, %s, %s, NULL);
                """,
                [
                    (
                        document_id,
                        chunk.chunk_index,
                        chunk.content,
                        Jsonb(chunk.metadata),
                    )
                    for chunk in chunks
                ],
            )
    conn.commit()
    return document_id
