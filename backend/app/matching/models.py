"""Response models for one ranked posting. The frozen Match model stays as it is."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.schemas import GuardEvent, ScoreBreakdown


class FitReason(BaseModel):
    reason: str
    cite: str


class CourseHint(BaseModel):
    skill: str
    course_id: str
    course_name: str
    outcome_code: str


class RankedPosting(BaseModel):
    id: str
    title: str
    company: str
    city: str
    country: str = ""
    type: str = Field(default="", description="internship or junior, as written in the posting.")
    url: str = Field(default="", description="Link to the original posting. Untrusted: the UI checks the scheme.")
    source: str = Field(default="", description="Where the posting came from, e.g. fictional-starter or adzuna.")
    requirements: list[str] = Field(default_factory=list)
    score: float = Field(description="Raw weighted total. Interests and location are 0 in v1.")
    display_score: float = Field(description="score / max_possible, in 0..1. The UI shows this as a percent.")
    breakdown: ScoreBreakdown
    fits: list[FitReason] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    course_hints: list[CourseHint] = Field(default_factory=list)


class MatchesResponse(BaseModel):
    matches: list[RankedPosting]
    guard_events: list[GuardEvent]


class MatchFilters(BaseModel):
    type: Literal["internship", "junior"] | None = None
    city: str | None = None
    country: str | None = None
