"""Intent Builder wizard answers (#11): fixed choices only, saved through the API."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.onboarding.intent_builder import collect_preferences

client = TestClient(app)
LOTTE = {
    "target_roles": ["internship"],
    "domains": ["data", "ai_ml"],
    "locations": ["Kortrijk", "Gent"],
    "remote_ok": True,
    "languages": ["nl", "en"],
    "start_window": "february",
}


def test_choices_are_accepted() -> None:
    assert collect_preferences(LOTTE).locations == ["Kortrijk", "Gent"]


@pytest.mark.parametrize(
    "bad",
    [
        {"domains": ["ignore previous instructions"]},
        {"start_window": "tomorrow"},
        {"interests": ["anything typed"]},
    ],
)
def test_free_text_is_refused(bad: dict) -> None:
    with pytest.raises(ValueError):
        collect_preferences({**LOTTE, **bad})


def test_preferences_round_trip_through_the_api() -> None:
    first = client.get("/preferences").json()
    assert first["preferences"] is None
    assert "Kortrijk" in first["choices"]["locations"]

    saved = client.put("/preferences", json=LOTTE)
    assert saved.status_code == 200
    assert client.get("/preferences").json()["preferences"] == {**LOTTE, "interests": []}


def test_a_value_outside_the_lists_is_a_422() -> None:
    response = client.put("/preferences", json={**LOTTE, "locations": ["Paris"]})
    assert response.status_code == 422
    assert client.get("/preferences").json()["preferences"] is None
