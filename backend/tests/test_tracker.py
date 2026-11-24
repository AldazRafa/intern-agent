"""Application tracker (#22): one status per posting, saved only with approval."""

from fastapi.testclient import TestClient

from app.main import app
from app.tracker import Application, load_applications, save_application

client = TestClient(app)
ETL = {"internship_id": "starter-etl", "status": "saved", "title": "Data engineering intern", "company": "North Sea Analytics", "city": "Kortrijk"}


def test_a_status_change_keeps_the_posting_details() -> None:
    save_application(Application(**ETL))
    rows = save_application(Application(internship_id="starter-etl", status="interview"))
    assert len(rows) == 1
    assert (rows[0].status, rows[0].title, rows[0].city) == ("interview", "Data engineering intern", "Kortrijk")
    assert rows[0].updated is not None
    assert load_applications() == rows


def test_the_api_lists_and_saves_with_approval() -> None:
    assert client.get("/applications").json() == {"applications": [], "statuses": ["saved", "applied", "interview", "offer", "rejected"]}
    saved = client.put("/applications", json={**ETL, "approved": True})
    assert saved.status_code == 200
    assert [row["status"] for row in client.get("/applications").json()["applications"]] == ["saved"]


def test_no_approval_or_an_unknown_status_changes_nothing() -> None:
    assert client.put("/applications", json=ETL).status_code == 422
    assert client.put("/applications", json={**ETL, "approved": False}).status_code == 422
    assert client.put("/applications", json={**ETL, "status": "hired", "approved": True}).status_code == 422
    assert load_applications() == []
