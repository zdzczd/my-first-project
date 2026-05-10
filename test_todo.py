import pytest
from fastapi.testclient import TestClient
from app import app, DATA_FILE


@pytest.fixture(autouse=True)
def clean_data():
    if DATA_FILE.exists():
        DATA_FILE.unlink()
    yield
    if DATA_FILE.exists():
        DATA_FILE.unlink()


client = TestClient(app)


def _create(title="买 groceries"):
    return client.post("/tasks", json={"title": title})


# ── CREATE ────────────────────────────────────────────────────

def test_create_task():
    r = _create()
    assert r.status_code == 201
    data = r.json()
    assert data["title"] == "买 groceries"
    assert data["completed"] is False
    assert data["completed_at"] is None
    assert "id" in data
    assert "created_at" in data


def test_create_task_trims_whitespace():
    r = _create("  遛狗  ")
    assert r.status_code == 201
    assert r.json()["title"] == "遛狗"


def test_create_task_empty_title():
    r = _create("   ")
    assert r.status_code == 422


def test_create_task_title_too_long():
    r = _create("x" * 501)
    assert r.status_code == 422


def test_create_task_ignores_extra_fields():
    r = client.post("/tasks", json={"title": "test", "completed": True, "xxx": 123})
    assert r.status_code == 201
    assert r.json()["completed"] is False


# ── LIST ──────────────────────────────────────────────────────

def test_list_empty():
    r = client.get("/tasks")
    assert r.status_code == 200
    assert r.json() == []


def test_list_sorted_by_created_desc():
    _create("A")
    _create("B")
    r = client.get("/tasks")
    titles = [t["title"] for t in r.json()]
    assert titles == ["B", "A"]


def test_list_filter_active():
    _create("A")
    r = _create("B")
    client.patch(f"/tasks/{r.json()['id']}/complete")
    active = client.get("/tasks?status=active").json()
    assert len(active) == 1
    assert all(not t["completed"] for t in active)


def test_list_filter_completed():
    r = _create("A")
    client.patch(f"/tasks/{r.json()['id']}/complete")
    completed = client.get("/tasks?status=completed").json()
    assert len(completed) == 1
    assert all(t["completed"] for t in completed)


def test_list_invalid_status():
    r = client.get("/tasks?status=invalid")
    assert r.status_code == 422


# ── COMPLETE ──────────────────────────────────────────────────

def test_complete_task():
    r = _create()
    tid = r.json()["id"]
    r2 = client.patch(f"/tasks/{tid}/complete")
    assert r2.status_code == 200
    assert r2.json()["completed"] is True
    assert r2.json()["completed_at"] is not None


def test_complete_already_completed():
    r = _create()
    tid = r.json()["id"]
    client.patch(f"/tasks/{tid}/complete")
    r2 = client.patch(f"/tasks/{tid}/complete")
    assert r2.status_code == 400


def test_complete_not_found():
    r = client.patch("/tasks/doesnotexist/complete")
    assert r.status_code == 404


# ── UNDO ──────────────────────────────────────────────────────

def test_undo_task():
    r = _create()
    tid = r.json()["id"]
    client.patch(f"/tasks/{tid}/complete")
    r2 = client.patch(f"/tasks/{tid}/undo")
    assert r2.status_code == 200
    assert r2.json()["completed"] is False
    assert r2.json()["completed_at"] is None


def test_undo_not_completed():
    r = _create()
    tid = r.json()["id"]
    r2 = client.patch(f"/tasks/{tid}/undo")
    assert r2.status_code == 400


def test_undo_not_found():
    r = client.patch("/tasks/doesnotexist/undo")
    assert r.status_code == 404


# ── DELETE ────────────────────────────────────────────────────

def test_delete_task():
    r = _create()
    tid = r.json()["id"]
    r2 = client.delete(f"/tasks/{tid}")
    assert r2.status_code == 200
    assert client.get("/tasks").json() == []


def test_delete_not_found():
    r = client.delete("/tasks/doesnotexist")
    assert r.status_code == 404


# ── ERROR FORMAT ──────────────────────────────────────────────

def test_error_format():
    r = client.delete("/tasks/doesnotexist")
    assert r.status_code == 404
    assert "error" in r.json()


# ── PERSISTENCE ───────────────────────────────────────────────

def test_data_persists_between_requests():
    _create("test")
    r = client.get("/tasks")
    assert len(r.json()) == 1
