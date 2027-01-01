from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from typing import Any

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".txt"}
_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


class InvalidDocumentError(ValueError):
    """Raised when an uploaded file cannot be accepted or parsed."""


@dataclass(frozen=True)
class ExtractedSegment:
    text: str
    metadata: dict[str, Any]


def extract_segments(filename: str, file_bytes: bytes) -> list[ExtractedSegment]:
    if not filename:
        raise InvalidDocumentError("Filename is required.")

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise InvalidDocumentError(
            f"Unsupported file type '{ext or '(none)'}'. Supported types: .pdf, .md, .txt."
        )

    if not file_bytes:
        raise InvalidDocumentError("Uploaded file is empty.")

    if ext == ".txt":
        return _extract_txt(filename, file_bytes)
    if ext == ".md":
        return _extract_md(filename, file_bytes)
    return _extract_pdf(filename, file_bytes)


def _decode_utf8(file_bytes: bytes) -> str:
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidDocumentError("File must be valid UTF-8 text.") from exc


def _extract_txt(filename: str, file_bytes: bytes) -> list[ExtractedSegment]:
    text = _decode_utf8(file_bytes).strip()
    if not text:
        raise InvalidDocumentError("Uploaded text file contains no content.")
    return [ExtractedSegment(text=text, metadata={"filename": filename})]


def _extract_md(filename: str, file_bytes: bytes) -> list[ExtractedSegment]:
    content = _decode_utf8(file_bytes)
    segments: list[ExtractedSegment] = []
    current_section: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if text:
            meta: dict[str, Any] = {"filename": filename}
            if current_section is not None:
                meta["section"] = current_section
            segments.append(ExtractedSegment(text=text, metadata=meta))

    for line in content.splitlines():
        match = _MD_HEADING_RE.match(line)
        if match:
            flush()
            buffer.clear()
            current_section = match.group(2).strip()
            buffer.append(line)
        else:
            buffer.append(line)

    flush()

    if not segments:
        raise InvalidDocumentError("Uploaded Markdown file contains no content.")
    return segments


def _extract_pdf(filename: str, file_bytes: bytes) -> list[ExtractedSegment]:
    try:
        reader = PdfReader(BytesIO(file_bytes))
    except Exception as exc:
        raise InvalidDocumentError("Invalid or unreadable PDF file.") from exc

    segments: list[ExtractedSegment] = []
    for page_number, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if page_text:
            segments.append(
                ExtractedSegment(
                    text=page_text,
                    metadata={"filename": filename, "page_number": page_number},
                )
            )

    if not segments:
        raise InvalidDocumentError("No extractable text found in PDF file.")
    return segments
