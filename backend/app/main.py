"""InternAgent HTTP API.

Routes live in ``app.api``. This module only builds the app.
"""

from fastapi import FastAPI

from app.api.routes import router

app = FastAPI(title="InternAgent", version="0.1.0")
app.include_router(router)
