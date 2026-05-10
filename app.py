import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

app = FastAPI(title="Todo API")
DATA_FILE = Path("todos.json")


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


def _load() -> list[dict]:
    if not DATA_FILE.exists():
        return []
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def _save(todos: list[dict]) -> None:
    DATA_FILE.write_text(json.dumps(todos, ensure_ascii=False, indent=2), encoding="utf-8")


class TaskCreate(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("标题不能为空")
        if len(stripped) > 500:
            raise ValueError("标题不能超过 500 字符")
        return stripped


@app.post("/tasks", status_code=201)
def create_task(body: TaskCreate):
    todos = _load()
    now = datetime.now(timezone.utc).isoformat()
    task = {
        "id": uuid.uuid4().hex[:12],
        "title": body.title,
        "completed": False,
        "created_at": now,
        "completed_at": None,
    }
    todos.append(task)
    _save(todos)
    return task


@app.get("/tasks")
def list_tasks(status: str = Query("all", pattern=r"^(all|active|completed)$")):
    todos = _load()
    if status == "active":
        todos = [t for t in todos if not t["completed"]]
    elif status == "completed":
        todos = [t for t in todos if t["completed"]]
    todos.sort(key=lambda t: t["created_at"], reverse=True)
    return todos


@app.patch("/tasks/{task_id}/complete")
def complete_task(task_id: str):
    todos = _load()
    for t in todos:
        if t["id"] == task_id:
            if t["completed"]:
                raise HTTPException(400, detail="任务已完成，无需重复操作")
            t["completed"] = True
            t["completed_at"] = datetime.now(timezone.utc).isoformat()
            _save(todos)
            return t
    raise HTTPException(404, detail="任务未找到")


@app.patch("/tasks/{task_id}/undo")
def undo_task(task_id: str):
    todos = _load()
    for t in todos:
        if t["id"] == task_id:
            if not t["completed"]:
                raise HTTPException(400, detail="任务当前未完成，无需撤销")
            t["completed"] = False
            t["completed_at"] = None
            _save(todos)
            return t
    raise HTTPException(404, detail="任务未找到")


@app.delete("/tasks/{task_id}", status_code=200)
def delete_task(task_id: str):
    todos = _load()
    for i, t in enumerate(todos):
        if t["id"] == task_id:
            del todos[i]
            _save(todos)
            return {"detail": "已删除"}
    raise HTTPException(404, detail="任务未找到")
