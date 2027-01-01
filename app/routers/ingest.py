from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel

from app.services.extractors import InvalidDocumentError
from app.services.ingest_service import ingest_document

router = APIRouter(tags=["ingest"])


class IngestResponse(BaseModel):
    document_id: int
    filename: str
    chunks_created: int
    status: str


@router.post("/ingest", response_model=IngestResponse)
async def ingest_file(file: UploadFile = File(...)) -> IngestResponse:
    file_bytes = await file.read()
    filename = file.filename or ""
    try:
        result = ingest_document(filename=filename, file_bytes=file_bytes)
    except InvalidDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return IngestResponse(
        document_id=result.document_id,
        filename=result.filename,
        chunks_created=result.chunks_created,
        status=result.status,
    )
