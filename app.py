import os
import sys
import uuid
import json as _json
from datetime import datetime, timezone
from typing import Optional

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse, HTMLResponse, StreamingResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

from database import get_db, init_db
from rewards import add_xp, check_streak, check_achievements


@asynccontextmanager
async def lifespan(fastapi_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="待办事项 API", docs_url=None, lifespan=lifespan)

CHINESE_SWAGGER_JS = """
<script>
(function() {
  const i18n = {
    "Swagger UI": "Swagger UI", "API documentation": "API 文档",
    "Explore": "浏览", "Try it out": "试用", "Cancel": "取消",
    "Execute": "执行", "Clear": "清除", "Close": "关闭",
    "Send Request": "发送请求", "Request URL": "请求 URL",
    "Server response": "服务器响应", "Code": "响应内容",
    "Details": "详情", "Responses": "响应",
    "Response body": "响应体", "Response headers": "响应头",
    "Request body": "请求体", "Example Value": "示例值",
    "Schema": "模型", "Parameters": "参数",
    "No parameters": "无参数", "Description": "描述",
    "Authorize": "授权", "Available authorizations": "可用授权",
    "Close authorization dialog": "关闭授权对话框",
    "Download": "下载", "Select an option": "选择一个选项",
    "Filter by tag": "按标签筛选", "Show/Hide": "显示/隐藏",
    "Expand operations": "展开全部", "Collapse operations": "折叠全部",
  };
  const observer = new MutationObserver(() => {
    document.querySelectorAll('*').forEach(el => {
      if (el.childNodes.length === 1 && el.childNodes[0].nodeType === 3) {
        const text = el.textContent.trim();
        if (i18n[text]) el.textContent = i18n[text];
      }
    });
  });
  observer.observe(document.body, { childList: true, subtree: true });
})();
</script>
"""


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


class TaskCreate(BaseModel):
    title: str
    category: str = ""
    priority: str = "medium"
    due_date: Optional[str] = None
    reminder_at: Optional[str] = None
    note: str = ""
    link: str = ""

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("标题不能为空")
        if len(stripped) > 500:
            raise ValueError("标题不能超过 500 字符")
        return stripped


def _task_row(row) -> dict:
    return {
        "id": row["id"], "title": row["title"], "category": row["category"],
        "priority": row["priority"], "due_date": row["due_date"],
        "reminder_at": row["reminder_at"], "sort_order": row["sort_order"],
        "completed": bool(row["completed"]), "created_at": row["created_at"],
        "completed_at": row["completed_at"], "note": row["note"], "link": row["link"],
    }


@app.post("/tasks", status_code=201)
def create_task(body: TaskCreate):
    db = get_db()
    now = datetime.now(timezone.utc).isoformat()
    max_order = db.execute("SELECT COALESCE(MAX(sort_order), -1) FROM tasks").fetchone()[0]
    tid = uuid.uuid4().hex[:12]
    db.execute(
        "INSERT INTO tasks (id,title,category,priority,due_date,reminder_at,sort_order,completed,created_at,completed_at,note,link) "
        "VALUES (?,?,?,?,?,?,?,0,?,NULL,?,?)",
        (tid, body.title, body.category, body.priority, body.due_date, body.reminder_at, max_order + 1, now, body.note, body.link))
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
    db.close()
    return _task_row(row)


@app.get("/tasks")
def list_tasks(
    status: str = Query("all", pattern=r"^(all|active|completed)$"),
    category: str = Query("", description="按分类筛选"),
    search: str = Query("", description="搜索标题"),
):
    db = get_db()
    conditions = []
    params = []
    if status == "active":
        conditions.append("completed=0")
    elif status == "completed":
        conditions.append("completed=1")
    if category:
        conditions.append("category=?")
        params.append(category)
    if search:
        conditions.append("title LIKE ?")
        params.append(f"%{search}%")
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    rows = db.execute(f"SELECT * FROM tasks {where} ORDER BY sort_order ASC", params).fetchall()
    db.close()
    return [_task_row(r) for r in rows]


@app.put("/tasks/{task_id}")
def update_task(task_id: str, body: TaskCreate):
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, detail="任务未找到")
    db.execute(
        "UPDATE tasks SET title=?,category=?,priority=?,due_date=?,reminder_at=?,note=?,link=? WHERE id=?",
        (body.title, body.category, body.priority, body.due_date, body.reminder_at, body.note, body.link, task_id))
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    db.close()
    return _task_row(row)


@app.patch("/tasks/{task_id}/sort")
def update_sort(task_id: str, body: dict):
    db = get_db()
    db.execute("UPDATE tasks SET sort_order=? WHERE id=?", (body["sort_order"], task_id))
    db.commit()
    db.close()
    return {"detail": "已更新排序"}


@app.patch("/tasks/{task_id}/complete")
def complete_task(task_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, detail="任务未找到")
    if row["completed"]:
        db.close()
        raise HTTPException(400, detail="任务已完成，无需重复操作")
    now = datetime.now(timezone.utc).isoformat()
    db.execute("UPDATE tasks SET completed=1, completed_at=? WHERE id=?", (now, task_id))
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    db.close()
    xp = 10
    if row["due_date"]: xp += 5
    if row["reminder_at"]: xp += 5
    add_xp(xp)
    check_streak()
    new_achievements = check_achievements()
    result = _task_row(row)
    result["xp_gained"] = xp
    result["new_achievements"] = new_achievements
    return result


@app.patch("/tasks/{task_id}/undo")
def undo_task(task_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, detail="任务未找到")
    if not row["completed"]:
        db.close()
        raise HTTPException(400, detail="任务当前未完成，无需撤销")
    db.execute("UPDATE tasks SET completed=0, completed_at=NULL WHERE id=?", (task_id,))
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    db.close()
    return _task_row(row)


@app.delete("/tasks/{task_id}", status_code=200)
def delete_task(task_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, detail="任务未找到")
    db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    db.commit()
    db.close()
    return {"detail": "已删除"}


@app.get("/settings")
def get_settings():
    db = get_db()
    rows = db.execute("SELECT key, value FROM settings").fetchall()
    db.close()
    return {r["key"]: r["value"] for r in rows}


@app.put("/settings")
def update_settings(body: dict):
    db = get_db()
    for k, v in body.items():
        db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (k, str(v)))
    db.commit()
    db.close()
    return {"detail": "已保存"}


@app.get("/export")
def export_data():
    db = get_db()
    tasks = [_task_row(r) for r in db.execute("SELECT * FROM tasks ORDER BY sort_order").fetchall()]
    db.close()
    return StreamingResponse(
        iter([_json.dumps(tasks, ensure_ascii=False, indent=2)]),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=todos-export.json"}
    )


@app.post("/import")
async def import_data(file: UploadFile):
    data = _json.loads(await file.read())
    db = get_db()
    for i, task in enumerate(data):
        db.execute(
            "INSERT OR REPLACE INTO tasks (id,title,category,priority,due_date,reminder_at,sort_order,completed,created_at,completed_at,note,link) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (task.get("id", uuid.uuid4().hex[:12]), task["title"], task.get("category", ""),
             task.get("priority", "medium"), task.get("due_date"), task.get("reminder_at"),
             i, task.get("completed", 0), task.get("created_at", datetime.now(timezone.utc).isoformat()),
             task.get("completed_at"), task.get("note", ""), task.get("link", "")))
    db.commit()
    db.close()
    return {"detail": f"已导入 {len(data)} 项"}


@app.get("/docs", include_in_schema=False)
async def chinese_swagger():
    html = get_swagger_ui_html(openapi_url=app.openapi_url, title=app.title + " - Swagger UI")
    body_str = html.body.decode() if isinstance(html.body, bytes) else html.body
    body_str = body_str.replace("</body>", CHINESE_SWAGGER_JS + "</body>")
    return HTMLResponse(content=body_str)


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/static/index.html")


if getattr(sys, 'frozen', False):
    static_dir = os.path.join(sys._MEIPASS, "static")
else:
    static_dir = "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")
