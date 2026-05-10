import pytest
from fastapi.testclient import TestClient
from app import app
from database import init_db, get_db, DB_PATH


@pytest.fixture(autouse=True)
def clean_data():
    import os
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()
    yield


client = TestClient(app)


def _create(**kwargs):
    data = {"title": "买 groceries", **kwargs}
    return client.post("/tasks", json=data)


# ── CREATE ────────────────────────────────────────────────────

def test_create_task():
    r = _create()
    assert r.status_code == 201
    data = r.json()
    assert data["title"] == "买 groceries"
    assert data["completed"] is False
    assert data["completed_at"] is None
    assert data["category"] == ""
    assert data["priority"] == "medium"
    assert "id" in data
    assert "created_at" in data


def test_create_task_with_new_fields():
    r = client.post("/tasks", json={
        "title": "开会", "category": "工作", "priority": "high",
        "due_date": "2026-05-12T14:00:00Z", "note": "准备PPT",
        "link": "https://example.com"
    })
    assert r.status_code == 201
    data = r.json()
    assert data["category"] == "工作"
    assert data["priority"] == "high"
    assert data["due_date"] == "2026-05-12T14:00:00Z"
    assert data["note"] == "准备PPT"
    assert data["link"] == "https://example.com"


def test_create_task_trims_whitespace():
    r = _create(title="  遛狗  ")
    assert r.status_code == 201
    assert r.json()["title"] == "遛狗"


def test_create_task_empty_title():
    r = _create(title="   ")
    assert r.status_code == 422


def test_create_task_title_too_long():
    r = _create(title="x" * 501)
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


def test_list_sorted_by_sort_order():
    client.post("/tasks", json={"title": "A"})
    client.post("/tasks", json={"title": "B"})
    r = client.get("/tasks")
    titles = [t["title"] for t in r.json()]
    assert titles == ["A", "B"]


def test_list_filter_active():
    r = client.post("/tasks", json={"title": "B"})
    client.patch(f"/tasks/{r.json()['id']}/complete")
    active = client.get("/tasks?status=active").json()
    assert len(active) == 0


def test_list_filter_completed():
    r = client.post("/tasks", json={"title": "A"})
    client.patch(f"/tasks/{r.json()['id']}/complete")
    completed = client.get("/tasks?status=completed").json()
    assert len(completed) == 1
    assert all(t["completed"] for t in completed)


def test_list_invalid_status():
    r = client.get("/tasks?status=invalid")
    assert r.status_code == 422


def test_list_search():
    client.post("/tasks", json={"title": "买 groceries"})
    client.post("/tasks", json={"title": "遛狗"})
    r = client.get("/tasks?search=groceries")
    assert len(r.json()) == 1
    assert r.json()[0]["title"] == "买 groceries"


def test_list_filter_category():
    client.post("/tasks", json={"title": "A", "category": "工作"})
    client.post("/tasks", json={"title": "B", "category": "生活"})
    r = client.get("/tasks?category=工作")
    assert len(r.json()) == 1


# ── UPDATE ────────────────────────────────────────────────────

def test_update_task():
    r = client.post("/tasks", json={"title": "old"})
    tid = r.json()["id"]
    r2 = client.put(f"/tasks/{tid}", json={"title": "new", "category": "学习"})
    assert r2.status_code == 200
    assert r2.json()["title"] == "new"
    assert r2.json()["category"] == "学习"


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


# ── SORT ──────────────────────────────────────────────────────

def test_sort_order():
    client.patch("/tasks/xxx/sort", json={"sort_order": 99})
    # not found is OK since task doesn't exist
    r = _create()
    tid = r.json()["id"]
    client.patch(f"/tasks/{tid}/sort", json={"sort_order": 5})
    r2 = client.get("/tasks")
    assert r2.json()[0]["sort_order"] == 5


# ── ERROR FORMAT ──────────────────────────────────────────────

def test_error_format():
    r = client.delete("/tasks/doesnotexist")
    assert r.status_code == 404
    assert "error" in r.json()


# ── PERSISTENCE ───────────────────────────────────────────────

def test_data_persists():
    _create(title="test")
    r = client.get("/tasks")
    assert len(r.json()) == 1


# ── SETTINGS ──────────────────────────────────────────────────

def test_get_settings():
    r = client.get("/settings")
    assert r.status_code == 200
    assert "theme" in r.json()
    assert "daily_goal" in r.json()


def test_update_settings():
    r = client.put("/settings", json={"theme": "dark", "daily_goal": "5"})
    assert r.status_code == 200
    r2 = client.get("/settings")
    assert r2.json()["theme"] == "dark"
    assert r2.json()["daily_goal"] == "5"
