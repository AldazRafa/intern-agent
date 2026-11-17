"""Shared contracts for InternAgent.

Agents pass these models around. They do not call Ollama or MCP.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

# Matching Agent weights. They must sum to 1.
MATCH_WEIGHTS: dict[str, float] = {
    "skills": 0.40,
    "semantic": 0.25,
    "interests": 0.15,
    "location": 0.10,
    "experience": 0.10,
}


class EvidenceSource(BaseModel):
    """Where a skill was observed. A skill with no source is not allowed."""

    kind: Literal["cv", "linkedin_pdf", "github", "leho", "project"]
    label: str
    locator: str = Field(description="File name, URL, repo path, or LEHO course id.")
    excerpt: str | None = None


class SkillEvidence(BaseModel):
    """One skill backed by at least one source."""

    name: str
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    sources: list[EvidenceSource] = Field(min_length=1)


class SkillPassport(BaseModel):
    """Verified skills for one student. Every skill carries its evidence."""

    student_id: str
    skills: list[SkillEvidence] = Field(default_factory=list)
    summary: str | None = None


class ProposedSkill(BaseModel):
    """One skill the model claims to have read. Code still has to check the quote."""

    name: str
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    quote: str
    chunk_id: str


class PassportProposal(BaseModel):
    """The model's draft. Nothing here is evidence until the quote check passes."""

    skills: list[ProposedSkill] = Field(default_factory=list)
    summary: str | None = None


class Preferences(BaseModel):
    """Structured answers from the Intent Builder multiple-choice wizard."""

    target_roles: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    remote_ok: bool = False
    languages: list[str] = Field(default_factory=list)
    start_window: str | None = None


class Internship(BaseModel):
    """One posting. The MVP reads a curated Belgian dataset; live search is later."""

    id: str
    title: str
    company: str
    location: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    domain: str | None = None
    deadline: date | None = None
    url: str | None = None
    country: str = "BE"


class ScoreBreakdown(BaseModel):
    """Component scores in [0, 1], before the fixed weights are applied."""

    skills: float = Field(ge=0, le=1)
    semantic: float = Field(ge=0, le=1)
    interests: float = Field(ge=0, le=1)
    location: float = Field(ge=0, le=1)
    experience: float = Field(ge=0, le=1)

    def weighted_total(self) -> float:
        """Return the weighted score in [0, 1]."""
        return (
            MATCH_WEIGHTS["skills"] * self.skills
            + MATCH_WEIGHTS["semantic"] * self.semantic
            + MATCH_WEIGHTS["interests"] * self.interests
            + MATCH_WEIGHTS["location"] * self.location
            + MATCH_WEIGHTS["experience"] * self.experience
        )


class Match(BaseModel):
    """A ranked internship for the dashboard and the Application Agent."""

    internship_id: str
    score: float = Field(
        ge=0,
        le=1,
        description="Weighted total in [0, 1]. The dashboard shows this as a percent.",
    )
    breakdown: ScoreBreakdown
    explanation: str
    skill_gaps: list[str] = Field(default_factory=list)
    status: Literal["new", "saved", "applied", "interview", "rejected", "offer"] = "new"


class GuardEvent(BaseModel):
    """One guardrail verdict for the dashboard log."""

    layer: Literal["input", "topic", "retrieval", "ingestion", "tool", "output", "evidence"]
    verdict: Literal["allow", "block", "flag"]
    detail: str


class TopicVerdict(BaseModel):
    """Whether one student question is in scope for the copilot."""

    on_topic: bool
    reason: str


class TraceEvent(BaseModel):
    """One copilot step: a model call, a tool call, or a guard verdict."""

    kind: Literal["model", "tool", "guard"]
    name: str
    detail: str


class DocumentChunk(BaseModel):
    """One citeable piece of an uploaded CV or LinkedIn PDF.

    ``text`` is the student's words. A later prompt must wrap that text
    before a model sees it. The upload is never trusted.
    """

    source_kind: Literal["cv", "linkedin_pdf"]
    file_name: str
    section: Literal[
        "education",
        "experience",
        "skills",
        "projects",
        "languages",
        "certifications",
        "other",
    ]
    page: int = Field(ge=1)
    chunk_id: str
    text: str
    origin: Literal["user_upload"] = "user_upload"
    suspicious: bool = False
