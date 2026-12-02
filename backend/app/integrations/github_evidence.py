"""Public GitHub repos as passport evidence (#7).

The student types a public username. We call the public GitHub REST API,
unauthenticated (60 requests an hour) unless a server-side ``GITHUB_TOKEN``
is set in ``.env``. No OAuth, no private repos, no student login.

Each own, non-fork repo becomes one ``DocumentChunk``. Descriptions, topics
and READMEs are written by whoever owns the repo, so they are untrusted: the
chunk goes through the ingestion scan, and the passport prompt wraps it with
``wrap_document`` like a CV chunk.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

import httpx

from app.config import get_settings
from app.guardrails.scan import flag_suspicious
from app.models.schemas import DocumentChunk

API = "https://api.github.com"
# ponytail: one README call per repo; 1 + MAX_REPOS calls per username keeps us far under 60/h.
MAX_REPOS = 10
README_CHARS = 500
TRANSPORT: httpx.BaseTransport | None = None  # tests put a recorded MockTransport here

_USERNAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
# Letters, digits, and single hyphens. No leading, trailing, or doubled hyphen. At most 39 characters.
_CHECK_USERNAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")
_USER_CACHE: dict[str, str] = {}


class GitHubError(ValueError):
    """The username is not valid, does not exist, or GitHub did not answer."""


class GitHubRateLimited(GitHubError):
    """GitHub's hourly limit is used up."""


def check_user(username: str) -> str:
    """One lookup of ``/users/<name>``. ``found``, ``not_found``, ``invalid``, or ``unavailable``.

    A bad name never leaves the machine. A found or missing user is remembered in memory.
    A rate limit or a timeout is not remembered, and it does not stop the CV upload.
    """
    name = username.strip()
    if not _CHECK_USERNAME.fullmatch(name):
        return "invalid"
    key = name.casefold()
    cached = _USER_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        with _client(timeout=3) as client:
            response = client.get(f"/users/{name}")
    except httpx.HTTPError:
        return "unavailable"
    if response.status_code == 200:
        _USER_CACHE[key] = "found"
        return "found"
    if response.status_code == 404:
        _USER_CACHE[key] = "not_found"
        return "not_found"
    return "unavailable"


def github_chunks(username: str) -> list[DocumentChunk]:
    """Return one chunk per public non-fork repo, most recently pushed first."""
    username = username.strip()
    if not _USERNAME.match(username):
        raise GitHubError("That is not a GitHub username.")
    with _client() as client:
        repos = _get(client, f"/users/{username}/repos", {"type": "owner", "sort": "pushed", "per_page": 100})
        if repos is None:
            raise GitHubError(f"There is no public GitHub user named {username}.")
        own = [repo for repo in repos if not repo.get("fork") and not repo.get("private")][:MAX_REPOS]
        return [_chunk(repo, _readme(client, repo["full_name"])) for repo in own]


def _client(timeout: float = 10) -> httpx.Client:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = get_settings().github_token.get_secret_value()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(base_url=API, headers=headers, timeout=timeout, transport=TRANSPORT)


def _get(client: httpx.Client, path: str, params: dict | None = None, raw: bool = False):
    """JSON (or raw text) for a 200, None for a 404. Anything else is an error."""
    headers = {"Accept": "application/vnd.github.raw"} if raw else None
    try:
        response = client.get(path, params=params, headers=headers)
    except httpx.HTTPError as exc:
        raise GitHubError("GitHub did not answer. Check the internet connection.") from exc
    if response.status_code == 404:
        return None
    if response.status_code in (403, 429) and response.headers.get("x-ratelimit-remaining") == "0":
        raise GitHubRateLimited(_rate_limit_message(response))
    if response.status_code != 200:
        raise GitHubError(f"GitHub answered {response.status_code}.")
    return response.text if raw else response.json()


def _rate_limit_message(response: httpx.Response) -> str:
    reset = response.headers.get("x-ratelimit-reset", "")
    when = (
        datetime.fromtimestamp(int(reset), tz=timezone.utc).strftime("%H:%M UTC")
        if reset.isdigit()
        else "an hour"
    )
    limit = response.headers.get("x-ratelimit-limit", "60")
    return (
        f"GitHub's limit of {limit} requests an hour is used up. Try again after {when}, "
        "or set GITHUB_TOKEN in .env on the server for 5,000 an hour."
    )


def _readme(client: httpx.Client, full_name: str) -> str:
    """The first README lines, spaces collapsed. Lines stay, so the scan can drop one bad line."""
    text = _get(client, f"/repos/{full_name}/readme", raw=True) or ""
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)[:README_CHARS]


def _chunk(repo: dict, readme: str) -> DocumentChunk:
    fields = {
        "Repository": repo["name"],
        "Language": repo.get("language") or "",
        "Topics": ", ".join(repo.get("topics") or []),
        "Description": " ".join((repo.get("description") or "").split()),
        "README excerpt": readme,
    }
    text = "\n".join(f"{key}: {value}" for key, value in fields.items() if value)
    return DocumentChunk(
        source_kind="github",
        file_name=f"github.com/{repo['full_name']}",
        section="projects",
        page=1,
        chunk_id=f"github-{repo['full_name'].casefold().replace('/', '-')}",
        text=text,
        suspicious=bool(flag_suspicious(text)),
    )
