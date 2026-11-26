"""InternAgent HTTP API.

Routes live in ``app.api``. This module only builds the app.
"""

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router


def _warm_up() -> None:
    """Load the embedding model and open Chroma once, so the first search is not the slow one."""
    try:
        from app.matching.rankers import COLLECTION
        from app.rag.embeddings import embed_texts
        from app.rag.vector_store import get_collection

        get_collection(COLLECTION)
        embed_texts(["warm up"])
    except Exception:  # noqa: BLE001 - Ollama may be down; the first real call reports it
        return


@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(title="InternAgent", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
