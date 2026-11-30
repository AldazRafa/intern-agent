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

    kind: Literal["cv", "linkedin_pdf", "linkedin_export", "github", "leho", "project"]
    label: str
    locator: str = Field(description="File name, URL, repo path, or LEHO course id.")
    excerpt: str | None = None


class SkillEvidence(BaseModel):
    """One skill backed by at least one source."""

    name: str
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    sources: list[EvidenceSource] = Field(min_length=1)


class EducationItem(BaseModel):
    """One programme copied from the CV. Dates stay as written."""

    institution: str
    degree: str
    field: str | None = None
    start: str | None = None
    end: str | None = None
    excerpt: str


class ProjectItem(BaseModel):
    """One project copied from the CV."""

    title: str
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    excerpt: str


class ExperienceItem(BaseModel):
    """One job copied from the CV. Dates stay as written."""

    organization: str
    role: str | None = None
    start: str | None = None
    end: str | None = None
    description: str | None = None
    excerpt: str


class SkillPassport(BaseModel):
    """Verified skills for one student. Every skill carries its evidence."""

    student_id: str
    skills: list[SkillEvidence] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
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


class ProposedEducation(BaseModel):
    """One programme the model claims to have read. Code still checks the excerpt."""

    institution: str
    degree: str
    field: str | None = None
    start: str | None = None
    end: str | None = None
    excerpt: str
    chunk_id: str


class ProposedProject(BaseModel):
    """One project the model claims to have read. Code still checks the excerpt."""

    title: str
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    excerpt: str
    chunk_id: str


class ProposedExperience(BaseModel):
    """One job the model claims to have read. Code still checks the excerpt."""

    organization: str
    role: str | None = None
    start: str | None = None
    end: str | None = None
    description: str | None = None
    excerpt: str
    chunk_id: str


class SectionsProposal(BaseModel):
    """Education, projects, and experience. Empty lists mean the CV did not say it."""

    @classmethod
    def model_json_schema(cls, *args, **kwargs):
        """Ask the model for all three lists. Defaults stay so Python can omit them."""
        schema = super().model_json_schema(*args, **kwargs)
        schema["required"] = ["education", "projects", "experience"]
        return schema

    education: list[ProposedEducation] = Field(
        default_factory=list,
        description=(
            "One item per education chunk. Copy the institution and the degree "
            "from that chunk into the excerpt."
        ),
    )
    projects: list[ProposedProject] = Field(
        default_factory=list,
        description=(
            "One item per projects chunk. Copy the title from that chunk into "
            "the excerpt. Leave this empty only when no chunk has section projects."
        ),
    )
    experience: list[ProposedExperience] = Field(
        default_factory=list,
        description=(
            "One item per experience chunk. Copy the organization from that "
            "chunk into the excerpt."
        ),
    )


class PassportExtractProposal(BaseModel):
    """Skills and the three CV sections, from one model call.

    The item models are the same ones the quote checks already know.
    """

    @classmethod
    def model_json_schema(cls, *args, **kwargs):
        """Ask for every list. Defaults stay so Python can omit one."""
        schema = super().model_json_schema(*args, **kwargs)
        schema["required"] = ["skills", "education", "projects", "experience"]
        return schema

    skills: list[ProposedSkill] = Field(
        default_factory=list,
        description="One skill per item in a skills list. Copy the quote from that chunk.",
    )
    summary: str | None = None
    education: list[ProposedEducation] = Field(
        default_factory=list,
        description=SectionsProposal.model_fields["education"].description,
    )
    projects: list[ProposedProject] = Field(
        default_factory=list,
        description=SectionsProposal.model_fields["projects"].description,
    )
    experience: list[ProposedExperience] = Field(
        default_factory=list,
        description=SectionsProposal.model_fields["experience"].description,
    )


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
    """One citeable piece of an uploaded CV, LinkedIn PDF, LinkedIn export row, or GitHub repo.

    ``text`` is the student's words. A later prompt must wrap that text
    before a model sees it. The upload is never trusted.
    """

    source_kind: Literal["cv", "linkedin_pdf", "linkedin_export", "github"]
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
