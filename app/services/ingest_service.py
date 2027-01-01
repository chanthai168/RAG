from dataclasses import dataclass
import hashlib

from app.db import get_connection
from app.repositories.document_repository import (
    create_document_with_chunks,
    get_document_by_hash,
)
from app.services.chunker import chunk_segments
from app.services.extractors import extract_segments


@dataclass(frozen=True)
class IngestResult:
    document_id: int
    filename: str
    chunks_created: int
    status: str


def ingest_document(filename: str, file_bytes: bytes) -> IngestResult:
    segments = extract_segments(filename, file_bytes)
    content_hash = hashlib.sha256(file_bytes).hexdigest()

    with get_connection() as conn:
        existing_id = get_document_by_hash(conn, content_hash)
        if existing_id is not None:
            return IngestResult(
                document_id=existing_id,
                filename=filename,
                chunks_created=0,
                status="already_exists",
            )

        chunks = chunk_segments(segments)
        document_id = create_document_with_chunks(
            conn=conn,
            filename=filename,
            content_hash=content_hash,
            chunks=chunks,
        )

    return IngestResult(
        document_id=document_id,
        filename=filename,
        chunks_created=len(chunks),
        status="created",
    )
