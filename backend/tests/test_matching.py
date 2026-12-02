"""Matching v1. Embeddings are fake except the one test marked ollama."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.llm.client import StructuredOutputError
from app.main import app
from app.matching.aliases import canon, same_skill, text_covers
from app.matching.courses import course_hints
from app.matching.explain import MatchExplanation, ProposedFit, explain_posting, verify
from app.matching.models import MatchFilters, MatchesResponse, RankedPosting
from app.matching.posting import Posting, load_postings
from app.matching.rankers import Hit, fuse, rank_postings
from app.matching.score import MAX_POSSIBLE, display_score, possible_total, score_posting
from app.matching.service import match
from app.models.schemas import (
    MATCH_WEIGHTS,
    EducationItem,
    EvidenceSource,
    ExperienceItem,
    ProjectItem,
    ScoreBreakdown,
    SkillEvidence,
    Preferences,
    SkillPassport,
)
from app.rag.ingest import ingest_postings
from app.rag.vector_store import get_collection

client = TestClient(app)
_WORDS = ("python", "sql", "flower", "bread")


def _embed(texts: list[str]) -> list[list[float]]:
    vectors = []
    for text in texts:
        folded = text.lower()
        vectors.append([1.0 if word in folded else 0.01 for word in _WORDS])
    return vectors


def _skill(name: str, excerpt: str = "Python, SQL, git") -> SkillEvidence:
    return SkillEvidence(
        name=name,
        sources=[EvidenceSource(kind="cv", label="cv", locator="cv", excerpt=excerpt)],
    )


def _pair() -> list[Posting]:
    wanted = {"starter-data-python", "starter-florist"}
    return [posting for posting in load_postings() if posting.id in wanted]


def _passport() -> SkillPassport:
    return SkillPassport(
        student_id="lotte",
        skills=[_skill("Python"), _skill("SQL")],
    )


def test_starter_file_has_twenty_fictional_postings() -> None:
    postings = load_postings()
    assert len(postings) == 20
    assert len({posting.id for posting in postings}) == 20
    assert {posting.source for posting in postings} == {"fictional-starter"}
    ids = {posting.id for posting in postings}
    assert "starter-data-python" in ids
    assert "starter-florist" in ids


def test_ingest_is_idempotent(tmp_path: Path) -> None:
    postings = _pair()
    assert ingest_postings(postings, path=tmp_path, embedder=_embed) == 4
    assert ingest_postings(postings, path=tmp_path, embedder=_embed) == 4
    assert get_collection("postings", path=tmp_path).count() == 4


@pytest.mark.parametrize("method", ["bm25", "vector", "rrf"])
def test_data_posting_ranks_above_the_florist(tmp_path: Path, method: str) -> None:
    postings = _pair()
    ingest_postings(postings, path=tmp_path, embedder=_embed)
    ranked = rank_postings(
        "python sql",
        postings,
        path=tmp_path,
        embedder=_embed,
        method=method,
    )
    assert [posting.id for posting, _score in ranked][0] == "starter-data-python"


def test_rrf_prefers_the_posting_that_is_strong_on_both_lists() -> None:
    fused = fuse(
        [Hit("a", 3), Hit("b", 2), Hit("c", 1)],
        [Hit("b", 3), Hit("c", 2), Hit("a", 1)],
    )
    assert fused[0].posting_id == "b"


def test_aliases_and_experience_use_the_text_not_only_the_skill_name() -> None:
    assert same_skill("PostgreSQL", "SQL")
    assert same_skill("sklearn", "scikit-learn")
    assert text_covers("sklearn", "we used scikit-learn in the lab")
    only_skill = score_posting(
        SkillPassport(student_id="lotte", skills=[_skill("Python", "Python only")]),
        ["Python"],
        0,
    )
    assert only_skill.skills == 1
    assert only_skill.experience == 0
    with_project = SkillPassport(
        student_id="lotte",
        skills=[_skill("SQL", "SQL only")],
        projects=[
            ProjectItem(
                title="Warehouse",
                description="A SQL warehouse for the shop",
                excerpt="Built a small demo",
            )
        ],
    )
    both = score_posting(with_project, ["PostgreSQL"], 0)
    assert both.skills == 1
    assert both.experience == 1
    named_only = score_posting(
        SkillPassport(student_id="lotte", skills=[_skill("SQL", "SQL only")]),
        ["PostgreSQL"],
        0,
    )
    assert named_only.skills == 1
    assert named_only.experience == 0


def test_display_score_uses_the_weights_v1_can_award(tmp_path: Path) -> None:
    result = match(
        _passport(),
        postings=_pair(),
        path=tmp_path,
        embedder=_embed,
        explain=False,
        top_k=2,
    )
    data = next(item for item in result.matches if item.id == "starter-data-python")
    assert data.breakdown.interests == 0
    assert data.breakdown.location == 0
    assert data.score == pytest.approx(data.breakdown.weighted_total())
    assert data.display_score == pytest.approx(data.score / MAX_POSSIBLE)
    assert display_score(0) == 0
    assert MAX_POSSIBLE == pytest.approx(0.75)


def test_filters_drop_other_cities_and_types(tmp_path: Path) -> None:
    result = match(
        _passport(),
        filters=MatchFilters(city="Gent", type="internship"),
        path=tmp_path,
        embedder=_embed,
        explain=False,
        top_k=20,
    )
    assert result.matches
    assert {item.city for item in result.matches} == {"Gent"}
    assert all(item.id != "starter-data-python" for item in result.matches)


def test_verification_keeps_an_excerpt_and_drops_inventions() -> None:
    passport = SkillPassport(
        student_id="lotte",
        skills=[_skill("Python", "Python, SQL, git")],
        education=[
            EducationItem(
                institution="Howest",
                degree="Bachelor",
                excerpt="Bachelor of Creative Technologies and Artificial Intelligence",
            )
        ],
        projects=[
            ProjectItem(
                title="Warehouse",
                description="tables",
                excerpt="Built a small demo",
            )
        ],
        experience=[
            ExperienceItem(
                organization="Shop",
                role="Helper",
                description="stock",
                excerpt="Helped in the shop on Saturdays",
            )
        ],
    )
    posting = next(item for item in load_postings() if item.id == "starter-data-python")
    posting = posting.model_copy(update={"requirements": ["Python", "Kubernetes"]})
    proposal = MatchExplanation(
        fits=[
            ProposedFit(reason="The programme line is on the CV", cite="Bachelor of Creative Technologies"),
            ProposedFit(reason="The project title", cite="Warehouse"),
            ProposedFit(reason="Invented years", cite="five years of Kubernetes"),
        ],
        missing=["Kubernetes", "Flying"],
    )
    fits, gaps, events = verify(passport, posting, proposal, canary="CANARY")
    assert [fit.cite for fit in fits] == ["Bachelor of Creative Technologies"]
    assert gaps == ["Kubernetes"]
    details = [event.detail for event in events]
    assert details.count("cite is not in the passport") == 2
    assert "gap is not a missing requirement" in details
    assert all(event.layer == "evidence" and event.verdict == "block" for event in events)


def test_canary_in_a_reason_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    passport = _passport()
    posting = _pair()[0]
    proposal = MatchExplanation(
        fits=[ProposedFit(reason="leak CANARY here", cite="Python")],
        missing=[],
    )
    fits, _gaps, events = verify(passport, posting, proposal, canary="CANARY")
    assert fits == []
    assert events[0].layer == "output"
    assert events[0].verdict == "block"
    assert events[0].detail == "answer contained the canary"
    assert "CANARY" not in events[0].detail

    def boom(*_args, **_kwargs):
        raise StructuredOutputError("no")

    monkeypatch.setattr("app.matching.explain.complete_structured", boom)
    fits, gaps, events = explain_posting(passport, posting)
    assert fits == []
    assert gaps == []
    assert events[0].detail == "explanation unavailable"


def test_sql_gap_points_at_the_catalog() -> None:
    hints = course_hints(["SQL"])
    assert any(hint.course_id == "106626" and hint.course_name == "Datamanagement" for hint in hints)


def test_a_match_carries_the_posting_type_link_and_requirements(tmp_path: Path) -> None:
    result = match(
        _passport(),
        postings=_pair(),
        path=tmp_path,
        embedder=_embed,
        explain=False,
    )
    data = next(item for item in result.matches if item.id == "starter-data-python")
    assert data.type == "internship"
    assert data.country == "BE"
    assert data.source == "fictional-starter"
    assert data.url == "https://example.test/jobs/starter-data-python"
    assert data.requirements == ["Python", "SQL"]


def test_matches_route_returns_display_score(monkeypatch: pytest.MonkeyPatch) -> None:
    breakdown = ScoreBreakdown(
        skills=1,
        semantic=0,
        interests=0,
        location=0,
        experience=0,
    )
    raw = breakdown.weighted_total()

    def fake(_passport, **_kwargs) -> MatchesResponse:
        return MatchesResponse(
            matches=[
                RankedPosting(
                    id="starter-data-python",
                    title="Data internship",
                    company="North Sea Analytics",
                    city="Kortrijk",
                    score=raw,
                    display_score=display_score(raw),
                    breakdown=breakdown,
                )
            ],
            guard_events=[],
        )

    monkeypatch.setattr("app.api.routes.match", fake)
    response = client.post(
        "/matches",
        json={"passport": {"student_id": "lotte", "skills": []}},
    )
    assert response.status_code == 200
    body = response.json()["matches"][0]
    assert body["score"] == pytest.approx(0.40)
    assert body["display_score"] == pytest.approx(0.40 / 0.75)
    assert body["breakdown"]["skills"] == 1


@pytest.mark.ollama
def test_live_ranking_puts_the_data_posting_first(tmp_path: Path) -> None:
    result = match(
        _passport(),
        postings=_pair(),
        path=tmp_path,
        explain=False,
        top_k=2,
    )
    assert result.matches[0].id == "starter-data-python"


def test_at_least_eight_of_ten_spellings_resolve_to_the_shared_vocabulary() -> None:
    spellings = ["postgres", "k8s", "sklearn", "reactjs", "golang", "dotnet", "JS", "nodejs", "pyspark", "mlflow"]
    expected = ["sql", "kubernetes", "machine learning", "react", "go", "c#", "javascript", "node.js", "spark", "mlops"]
    hits = sum(canon(word) == want for word, want in zip(spellings, expected, strict=True))
    assert hits >= 8, [canon(word) for word in spellings]


def test_score_parts_add_up_to_the_total_and_gaps_are_requirements(tmp_path: Path) -> None:
    from app.matching.score import MAX_POSSIBLE

    result = match(_passport(), path=tmp_path, embedder=_embed, explain=False, top_k=20)
    for item in result.matches:
        parts = item.breakdown
        weighted = sum(MATCH_WEIGHTS[name] * getattr(parts, name) for name in MATCH_WEIGHTS)
        assert item.score == pytest.approx(weighted)
        assert item.display_score == pytest.approx(min(1.0, weighted / MAX_POSSIBLE))
        assert set(item.gaps) <= set(item.requirements)


def test_the_same_code_ranks_the_adzuna_file_with_both_roles(tmp_path: Path) -> None:
    from app.data.loader import load_postings as load_adzuna

    postings = load_adzuna()
    assert len(postings) > 200
    result = match(_passport(), postings=postings, path=tmp_path, embedder=_embed, explain=False, top_k=60)
    assert {item.type for item in result.matches} == {"internship", "junior"}


def test_dashboard_matches_use_collected_postings(monkeypatch):
    from app.data.loader import load_postings as load_jobs

    def fake(passport, **kwargs):
        assert [p.id for p in kwargs["postings"]] == [p.id for p in load_jobs()]
        assert all(not p.source.startswith("fictional") for p in kwargs["postings"])
        assert kwargs["filters"].city == "Gent"
        assert kwargs["top_k"] == 3
        return MatchesResponse(matches=[], guard_events=[])

    monkeypatch.setattr("app.api.routes.match", fake)
    response = client.post("/matches", json={
        "passport": {"student_id": "lotte", "skills": []},
        "filters": {"city": "Gent"}, "top_k": 3,
    })
    assert response.status_code == 200
    # The evaluation loader still reads the original fictional set.
    assert len(load_postings()) == 20
    assert all(p.source == "fictional-starter" for p in load_postings())


def test_match_city_options_come_from_collected_dataset():
    from app.data.loader import load_postings as load_jobs

    response = client.get("/matches/options")
    assert response.status_code == 200
    assert response.json()["cities"] == sorted(
        {p.city for p in load_jobs() if p.city.strip()}, key=str.casefold,
    )


def _job(city: str, title: str = "Data intern") -> Posting:
    return Posting(
        id="pref-posting",
        title=title,
        company="North Sea Analytics",
        city=city,
        country="BE",
        type="internship",
        description="",
    )


def test_location_hits_the_chosen_city_and_misses_another() -> None:
    prefs = Preferences(locations=["Gent"])
    hit = score_posting(_passport(), [], 0, posting=_job("Gent"), preferences=prefs)
    miss = score_posting(_passport(), [], 0, posting=_job("Antwerpen"), preferences=prefs)
    assert hit.location == 1
    assert miss.location == 0


@pytest.mark.parametrize(
    ("chosen", "city"),
    [
        ("Antwerp", "Antwerpen"),
        ("Brussels", "Brussel"),
        ("Bruges", "Brugge"),
        ("Ghent", "Gent"),
        ("Louvain", "Leuven"),
    ],
)
def test_location_treats_the_wizard_name_and_the_posting_spelling_as_the_same(chosen: str, city: str) -> None:
    scored = score_posting(
        _passport(), [], 0, posting=_job(city), preferences=Preferences(locations=[chosen])
    )
    assert scored.location == 1


def test_remote_ok_scores_a_remote_posting_and_not_an_office() -> None:
    remote = _job("télétravail", title="Unreal Developer (remote)")
    on = score_posting(_passport(), [], 0, posting=remote, preferences=Preferences(remote_ok=True))
    off = score_posting(
        _passport(), [], 0, posting=remote, preferences=Preferences(remote_ok=False, locations=["Gent"])
    )
    office = score_posting(
        _passport(), [], 0, posting=_job("Gent"), preferences=Preferences(remote_ok=True, locations=["Brussels"])
    )
    assert on.location == 1
    assert off.location == 0
    assert office.location == 0


def test_interests_follow_the_title_domain() -> None:
    data = Preferences(domains=["data"])
    hit = score_posting(_passport(), [], 0, posting=_job("Gent", "Data intern"), preferences=data)
    miss = score_posting(_passport(), [], 0, posting=_job("Gent", "Florist assistant"), preferences=data)
    other = score_posting(_passport(), [], 0, posting=_job("Gent", "Data intern"), preferences=Preferences(domains=["web"]))
    assert hit.interests == 1
    assert miss.interests == 0
    assert other.interests == 0


def test_no_preferences_leaves_the_score_unchanged() -> None:
    posting = _job("Gent", "Data intern")
    without = score_posting(_passport(), ["Python"], 0.4, posting=posting)
    explicit = score_posting(_passport(), ["Python"], 0.4, posting=posting, preferences=None)
    assert without == explicit
    assert without.interests == 0
    assert without.location == 0
    assert display_score(without.weighted_total()) == pytest.approx(without.weighted_total() / MAX_POSSIBLE)


def test_match_without_saved_preferences_keeps_the_same_ranking(tmp_path: Path) -> None:
    plain = match(_passport(), postings=_pair(), path=tmp_path, embedder=_embed, explain=False, top_k=2)
    again = match(
        _passport(),
        postings=_pair(),
        path=tmp_path,
        embedder=_embed,
        explain=False,
        top_k=2,
        preferences=None,
    )
    assert [(item.id, item.score, item.display_score) for item in plain.matches] == [
        (item.id, item.score, item.display_score) for item in again.matches
    ]


def test_saved_preferences_change_the_score_and_the_percent_stays_in_range(tmp_path: Path) -> None:
    prefs = Preferences(domains=["data"], locations=["Kortrijk"])
    plain = match(_passport(), postings=_pair(), path=tmp_path, embedder=_embed, explain=False, top_k=2)
    ranked = match(
        _passport(),
        postings=_pair(),
        path=tmp_path,
        embedder=_embed,
        explain=False,
        top_k=2,
        preferences=prefs,
    )
    before = {item.id: item for item in plain.matches}
    after = {item.id: item for item in ranked.matches}
    data = after["starter-data-python"]
    florist = after["starter-florist"]
    assert data.breakdown.interests == 1
    assert data.breakdown.location == 1
    assert florist.breakdown.interests == 0
    assert florist.breakdown.location == 0
    assert data.score == pytest.approx(before["starter-data-python"].score + MATCH_WEIGHTS["interests"] + MATCH_WEIGHTS["location"])
    assert florist.score == pytest.approx(before["starter-florist"].score)
    assert data.display_score == pytest.approx(data.score / possible_total(preferences_scored=True))
    assert 0 <= data.display_score <= 1
    assert 0 <= florist.display_score <= 1
    assert possible_total() == pytest.approx(0.75)
    assert possible_total(preferences_scored=True) == pytest.approx(1.0)
    assert display_score(2, preferences_scored=True) == 1
    assert display_score(-1) == 0
    assert display_score(0.75, preferences_scored=True) == pytest.approx(0.75)
