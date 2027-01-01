from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import app


def _build_minimal_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    pdf.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)


def _delete_document(document_id: int) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM documents WHERE id = %s;", (document_id,))
        conn.commit()


def test_ingest_txt_and_idempotency() -> None:
    paragraph = (
        "Retrieval-augmented generation grounds LLM responses in retrieved "
        "context chunks stored in PostgreSQL with pgvector. "
    ) * 6
    content = f"{paragraph}\n\n{paragraph}\n\n{paragraph}".encode("utf-8")

    document_id: int | None = None
    try:
        with TestClient(app) as client:
            first = client.post(
                "/ingest",
                files={"file": ("notes.txt", content, "text/plain")},
            )
            assert first.status_code == 200
            first_data = first.json()
            assert first_data["status"] == "created"
            assert first_data["filename"] == "notes.txt"
            assert first_data["chunks_created"] >= 2
            document_id = first_data["document_id"]

            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT filename, content_hash FROM documents WHERE id = %s;",
                        (document_id,),
                    )
                    doc_row = cur.fetchone()
                    assert doc_row is not None
                    assert doc_row[0] == "notes.txt"
                    assert len(doc_row[1]) == 64

                    cur.execute(
                        """
                        SELECT chunk_index, content, metadata, embedding
                        FROM chunks
                        WHERE document_id = %s
                        ORDER BY chunk_index;
                        """,
                        (document_id,),
                    )
                    chunk_rows = cur.fetchall()
                    assert len(chunk_rows) == first_data["chunks_created"]
                    for expected_idx, row in enumerate(chunk_rows):
                        assert row[0] == expected_idx
                        assert len(row[1]) > 0
                        assert row[2]["filename"] == "notes.txt"
                        assert row[3] is None

            second = client.post(
                "/ingest",
                files={"file": ("notes.txt", content, "text/plain")},
            )
            assert second.status_code == 200
            second_data = second.json()
            assert second_data["status"] == "already_exists"
            assert second_data["document_id"] == document_id
            assert second_data["chunks_created"] == 0
    finally:
        if document_id is not None:
            _delete_document(document_id)


def test_ingest_markdown_preserves_section_metadata() -> None:
    md_bytes = (
        b"# Overview\n\n"
        b"This is the overview section of the RAG backend.\n\n"
        b"## Architecture\n\n"
        b"Routers delegate to services which call repositories.\n"
    )

    document_id: int | None = None
    try:
        with TestClient(app) as client:
            response = client.post(
                "/ingest",
                files={"file": ("guide.md", md_bytes, "text/markdown")},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "created"
            assert data["chunks_created"] == 2
            document_id = data["document_id"]

            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT metadata
                        FROM chunks
                        WHERE document_id = %s
                        ORDER BY chunk_index;
                        """,
                        (document_id,),
                    )
                    rows = cur.fetchall()
                    assert [row[0]["section"] for row in rows] == [
                        "Overview",
                        "Architecture",
                    ]
                    assert all(row[0]["filename"] == "guide.md" for row in rows)
    finally:
        if document_id is not None:
            _delete_document(document_id)


def test_ingest_pdf_preserves_page_number_metadata() -> None:
    pdf_bytes = _build_minimal_pdf("Hello RAG World from PDF page one.")

    document_id: int | None = None
    try:
        with TestClient(app) as client:
            response = client.post(
                "/ingest",
                files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "created"
            assert data["chunks_created"] == 1
            document_id = data["document_id"]

            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT content, metadata FROM chunks WHERE document_id = %s;",
                        (document_id,),
                    )
                    row = cur.fetchone()
                    assert row is not None
                    assert "Hello RAG World" in row[0]
                    assert row[1] == {"filename": "sample.pdf", "page_number": 1}
    finally:
        if document_id is not None:
            _delete_document(document_id)


def test_ingest_rejects_unsupported_and_empty_files() -> None:
    with TestClient(app) as client:
        bad_ext = client.post(
            "/ingest",
            files={"file": ("data.csv", b"a,b,c\n1,2,3\n", "text/csv")},
        )
        assert bad_ext.status_code == 400

        empty_file = client.post(
            "/ingest",
            files={"file": ("empty.txt", b"   \n", "text/plain")},
        )
        assert empty_file.status_code == 400
