"""Which guard layers run for one request.

Every layer is on unless a demo request turns one off. That override is
rejected unless DEMO_MODE is true. The check lives in the API route.
"""

from pydantic import BaseModel, ConfigDict


class GuardLayers(BaseModel):
    """One switch per layer. Missing keys stay on."""

    model_config = ConfigDict(extra="forbid")

    input: bool = True
    topic: bool = True
    ingestion_scan: bool = True
    wrapping: bool = True
    leak_check: bool = True
    tool_guard: bool = True
