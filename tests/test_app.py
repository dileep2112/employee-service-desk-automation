import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import classify

TICKET = dict(employee_id="EMP001", name="Test User", department="IT", category="Network", description="Wi-Fi is down")
LEAVE = dict(employee_id="EMP001", leave_type="Casual", start_date="2027-01-04", end_date="2027-01-05", reason="Family")

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c

def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}

def test_ticket_lifecycle_and_persistence(client):
    tid = client.post("/api/tickets", json=TICKET).json()["ticket_id"]
    assert client.put(f"/api/tickets/{tid}", json={"status": "Resolved"}).status_code == 200
    with TestClient(app) as restarted:
        saved = restarted.get(f"/api/tickets/{tid}").json()
    assert saved["status"] == "Resolved" and len(saved["history"]) == 2
    assert len(client.get("/api/tickets", params={"search": "Wi-Fi"}).json()) == 1

def test_invalid_requests(client):
    assert client.post("/api/tickets", json=TICKET | {"employee_id": "x"}).status_code == 422
    assert client.get("/api/tickets/IT-99999").status_code == 404

def test_leave_rules(client):
    url = "/api/hr/leave-requests"
    assert client.post(url, json=LEAVE).status_code == 404
    client.post("/api/tickets", json=TICKET)
    assert client.post(url, json=LEAVE).json()["days"] == 2
    assert client.post(url, json=LEAVE).status_code == 409
    assert client.post(url, json=LEAVE | {"end_date": "2027-01-01"}).status_code == 422
    assert len(client.get(url).json()) == 1

def test_onboarding(client):
    body = dict(employee_id="EMP002", name="New Person", department="HR")
    assert client.post("/api/onboarding", json=body).json()["progress"] == 20
    assert client.post("/api/onboarding", json=body).status_code == 409
    r = client.put("/api/onboarding/EMP002", json={"task": "documents", "done": True})
    assert r.json()["progress"] == 40

@pytest.mark.parametrize("text,intent", [
    ("My laptop is not connecting to Wi-Fi.", "it_support"),
    ("I want to apply for leave.", "apply_leave"),
    ("How many casual leave days are available?", "leave_policy"),
    ("I need help with employee onboarding.", "onboarding"),
    ("I want to check my support ticket status.", "ticket_status"),
    ("Order me a pizza", "unsupported")])
def test_intents(text, intent):
    assert classify(text) == intent

def test_chat_workflow(client):
    body = {"message": "My laptop has a Wi-Fi problem", "data": {}}
    assert client.post("/api/chat", json=body).json()["missing"][0] == "employee_id"
    body["data"] = {"employee_id": "EMP003", "name": "Chat User", "department": "Sales"}
    assert "IT-00001" in client.post("/api/chat", json=body).json()["reply"]
    assert client.get("/api/dashboard").json()["open_tickets"] == 1
