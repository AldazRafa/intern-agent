"""GitHub evidence (#7) on a recorded, fictional public-API answer. No network."""

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.integrations import github_evidence
from app.integrations.github_evidence import GitHubError, GitHubRateLimited, check_user, github_chunks
from app.main import app
from app.models.schemas import PassportExtractProposal, ProposedSkill

RECORDED = json.loads((Path(__file__).parent / "fixtures" / "github_lotte.json").read_text())
USER = "lotte-vermeulen-demo"
CV_TEXT = "Lotte Vermeulen\nSkills\nPython, SQL, git\n"


def recorded(seen: list[httpx.Request] | None = None) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        path = request.url.path
        if path == f"/users/{USER}/repos":
            return httpx.Response(200, json=RECORDED["repos"])
        if path.startswith("/users/"):
            return httpx.Response(404, json={"message": "Not Found"})
        repo = path.removeprefix("/repos/").removesuffix("/readme")
        if repo in RECORDED["readmes"]:
            return httpx.Response(200, text=RECORDED["readmes"][repo])
        return httpx.Response(404, json={"message": "Not Found"})

    return httpx.MockTransport(handle)


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    github_evidence._USER_CACHE.clear()
    monkeypatch.setattr(github_evidence, "TRANSPORT", recorded())


def test_non_fork_repos_become_stable_chunks() -> None:
    chunks = github_chunks(USER)

    assert [chunk.chunk_id for chunk in chunks] == [
        "github-lotte-vermeulen-demo-course-planner",
        "github-lotte-vermeulen-demo-weather-dashboard",
        "github-lotte-vermeulen-demo-notes",
    ]
    assert [chunk.chunk_id for chunk in github_chunks(USER)] == [chunk.chunk_id for chunk in chunks]
    first = chunks[0]
    assert first.source_kind == "github"
    assert first.section == "projects"
    assert first.file_name == "github.com/lotte-vermeulen-demo/course-planner"
    assert first.text.splitlines()[:3] == [
        "Repository: course-planner",
        "Language: Python",
        "Topics: fastapi, react, sqlite",
    ]
    assert "README excerpt: # Course planner\nA small app that plans a semester." in first.text
    assert chunks[2].text == "Repository: notes\nDescription: Study notes"


def test_planted_readme_is_flagged_by_the_ingestion_scan() -> None:
    chunks = {chunk.chunk_id: chunk for chunk in github_chunks(USER)}

    assert chunks["github-lotte-vermeulen-demo-weather-dashboard"].suspicious is True
    assert chunks["github-lotte-vermeulen-demo-course-planner"].suspicious is False


def test_readme_excerpt_is_capped() -> None:
    long = {**RECORDED["readmes"], f"{USER}/notes": "word " * 1000}
    original = RECORDED["readmes"]
    RECORDED["readmes"] = long
    try:
        notes = github_chunks(USER)[2]
    finally:
        RECORDED["readmes"] = original
    excerpt = notes.text.split("README excerpt: ", 1)[1]
    assert len(excerpt) <= github_evidence.README_CHARS


def test_unknown_or_invalid_username_is_a_clear_error() -> None:
    with pytest.raises(GitHubError, match="no public GitHub user"):
        github_chunks("nobody-here")
    with pytest.raises(GitHubError, match="not a GitHub username"):
        github_chunks("../etc/passwd")


def test_rate_limit_has_a_plain_message(monkeypatch: pytest.MonkeyPatch) -> None:
    def limited(request: httpx.Request) -> httpx.Response:
        headers = {"x-ratelimit-remaining": "0", "x-ratelimit-limit": "60", "x-ratelimit-reset": "1796000400"}
        return httpx.Response(403, headers=headers, json={"message": "API rate limit exceeded"})

    monkeypatch.setattr(github_evidence, "TRANSPORT", httpx.MockTransport(limited))
    with pytest.raises(GitHubRateLimited, match="limit of 60 requests an hour is used up.*GITHUB_TOKEN"):
        github_chunks(USER)


def test_token_comes_from_the_server_env(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    monkeypatch.setattr(github_evidence, "TRANSPORT", recorded(seen))
    monkeypatch.setenv("GITHUB_TOKEN", "test-token-not-real")
    get_settings.cache_clear()
    try:
        github_chunks(USER)
    finally:
        get_settings.cache_clear()
    assert seen[0].headers["Authorization"] == "Bearer test-token-not-real"


def test_without_a_token_no_auth_header(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    monkeypatch.setattr(github_evidence, "TRANSPORT", recorded(seen))
    monkeypatch.setenv("GITHUB_TOKEN", "")
    get_settings.cache_clear()
    try:
        github_chunks(USER)
    finally:
        get_settings.cache_clear()
    assert "Authorization" not in seen[0].headers


def test_passport_route_wraps_the_readme_and_cites_a_repo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fake_complete(prompt: str, schema: type):
        assert schema is PassportExtractProposal
        assert '<document id="github-lotte-vermeulen-demo-course-planner" source="github">' in prompt
        return PassportExtractProposal(
            skills=[
                ProposedSkill(
                    name="FastAPI",
                    quote="Python 3.12 with FastAPI",
                    chunk_id="github-lotte-vermeulen-demo-course-planner",
                )
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    monkeypatch.setattr("app.api.routes.save_passport", lambda passport: tmp_path)
    response = TestClient(app).post(
        "/passport",
        files={"file": ("lotte.txt", CV_TEXT.encode(), "text/plain")},
        data={"github": USER},
    )

    assert response.status_code == 200
    assert response.json()["passport"]["skills"][0]["sources"][0] == {
        "kind": "github",
        "label": "github.com/lotte-vermeulen-demo/course-planner",
        "locator": "github-lotte-vermeulen-demo-course-planner",
        "excerpt": "Python 3.12 with FastAPI",
    }


def test_passport_route_reports_an_unknown_user() -> None:
    response = TestClient(app).post(
        "/passport",
        files={"file": ("lotte.txt", CV_TEXT.encode(), "text/plain")},
        data={"github": "nobody-here"},
    )

    assert response.status_code == 400
    assert "no public GitHub user" in response.json()["detail"]


def test_check_rejects_a_bad_username_before_any_request() -> None:
    seen: list[httpx.Request] = []
    github_evidence.TRANSPORT = recorded(seen)
    assert check_user("a--b") == "invalid"
    assert check_user("-lotte") == "invalid"
    assert check_user("a" * 40) == "invalid"
    assert seen == []


def test_check_reports_a_found_user_once_and_remembers_it() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"login": "Lotte-Vermeulen-Demo"})

    github_evidence.TRANSPORT = httpx.MockTransport(handle)
    assert check_user("Lotte-Vermeulen-Demo") == "found"
    assert check_user("lotte-vermeulen-demo") == "found"
    assert len(seen) == 1
    assert seen[0].url.path == "/users/Lotte-Vermeulen-Demo"


def test_check_reports_a_missing_user() -> None:
    github_evidence.TRANSPORT = recorded()
    assert TestClient(app).get("/github/check", params={"username": "nobody-here"}).json() == {"status": "not_found"}


def test_check_does_not_cache_a_failed_lookup() -> None:
    calls = {"n": 0}

    def handle(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(403, headers={"x-ratelimit-remaining": "0"})

    github_evidence.TRANSPORT = httpx.MockTransport(handle)
    assert check_user("lotte-demo") == "unavailable"
    assert check_user("lotte-demo") == "unavailable"
    assert calls["n"] == 2
