"""InternAgent HTTP API.

Only the health probe is wired up. Agent routes land in app.api once the
pipeline exists.
"""

from fastapi import FastAPI

app = FastAPI(title="InternAgent", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness probe. Does not call Ollama or any model provider."""
    return {"status": "ok"}
