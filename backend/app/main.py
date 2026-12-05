"""InternAgent HTTP API.

Routes live in ``app.api``. This module only builds the app.
"""

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.llm.warmup import warm_models


@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=warm_models, daemon=True).start()
    yield


app = FastAPI(title="InternAgent", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
