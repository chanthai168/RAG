from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import init_db
from app.routers.health import router as health_router
from app.routers.ingest import router as ingest_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="RAG Backend", lifespan=lifespan)
app.include_router(health_router)
app.include_router(ingest_router)
