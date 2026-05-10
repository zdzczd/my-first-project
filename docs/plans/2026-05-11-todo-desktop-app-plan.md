# 待办事项桌面应用 v2.0 — 实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将待办事项 API 升级为 PyWebView 桌面应用，SQLite 存储，完整图标/动画/奖励系统。

**Architecture:** PyWebView 原生窗口内嵌 HTML/CSS/JS 前端，通过 localhost HTTP 调用 FastAPI 后端，SQLite 持久化。

**Tech Stack:** Python 3.14, FastAPI, SQLite (aiosqlite), PyWebView, HTML/CSS/JS (无框架), PyInstaller

---

## Phase 1: 数据库 & 后端迁移

### Task 1: 安装依赖 & 创建数据库模块

**Files:**
- Create: `database.py`
- Modify: `requirements.txt`

**Step 1: 更新 requirements.txt**

```bash
cat > requirements.txt << 'EOF'
fastapi>=0.100.0
uvicorn>=0.20.0
httpx>=0.27.0
pytest>=8.0.0
pywebview>=5.0
pyinstaller>=6.0
EOF
pip install pywebview pyinstaller -q
```

**Step 2: 创建 database.py**

```python
import sqlite3
import os
import uuid
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "todos.db")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            category TEXT DEFAULT '',
            priority TEXT DEFAULT 'medium',
            due_date TEXT,
            reminder_at TEXT,
            sort_order INTEGER DEFAULT 0,
            completed INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            completed_at TEXT,
            note TEXT DEFAULT '',
            link TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        INSERT OR IGNORE INTO settings (key, value) VALUES ('theme', 'light');
        INSERT OR IGNORE INTO settings (key, value) VALUES ('daily_goal', '3');
        INSERT OR IGNORE INTO settings (key, value) VALUES ('xp', '0');
        INSERT OR IGNORE INTO settings (key, value) VALUES ('streak', '0');
        INSERT OR IGNORE INTO settings (key, value) VALUES ('last_streak_date', '');
        INSERT OR IGNORE INTO settings (key, value) VALUES ('achievements', '[]');
    """)
    conn.commit()
    conn.close()
```

**Step 3: 验证**

```bash
python -c "from database import init_db, get_db; init_db(); c=get_db(); c.execute('SELECT name FROM sqlite_master WHERE type=\"table\"'); print([r[0] for r in c.fetchall()])"
```

Expected: `['tasks', 'settings']`

**Step 4: Commit**

```bash
git add database.py requirements.txt && git commit -m "feat: SQLite 数据库模块，tasks + settings 表"
```

---

### Task 2: 重写 app.py — 模型 & CRUD

**Files:**
- Modify: `app.py` (重写后端逻辑，保留 app 实例和 UI_HTML)

将 JSON 存储全部替换为 SQLite 调用，新增字段 category/priority/due_date/note/link/sort_order。

**Step 1: 写测试**

更新 `test_todo.py` 适配新字段：

```python
def test_create_task_with_new_fields():
    r = client.post("/tasks", json={
        "title": "开会",
        "category": "工作",
        "priority": "high",
        "due_date": "2026-05-12T14:00:00Z",
        "note": "准备PPT",
        "link": "https://example.com"
    })
    assert r.status_code == 201
    data = r.json()
    assert data["category"] == "工作"
    assert data["priority"] == "high"
    assert data["due_date"] == "2026-05-12T14:00:00Z"
    assert data["note"] == "准备PPT"
    assert data["link"] == "https://example.com"

def test_update_task():
    r = client.post("/tasks", json={"title": "old"})
    tid = r.json()["id"]
    r2 = client.put(f"/tasks/{tid}", json={"title": "new", "category": "学习"})
    assert r2.status_code == 200
    assert r2.json()["title"] == "new"

def test_sort_order():
    t1 = client.post("/tasks", json={"title": "A", "sort_order": 2})
    t2 = client.post("/tasks", json={"title": "B", "sort_order": 1})
    r = client.get("/tasks")
    assert r.json()[0]["title"] == "B"  # sort_order 小的在前
```

**Step 2: 运行测试验证失败**

```bash
pytest test_todo.py::test_create_task_with_new_fields -v
```

**Step 3: 实现**

重写 `app.py` 核心逻辑（保留 FastAPI app、UI_HTML、错误处理结构）：
- TaskCreate 模型新增所有可选字段
- 所有路由用 `get_db()` 操作 SQLite
- GET /tasks 支持 `sort_by` 参数
- 新增 PUT /tasks/{id} 编辑任务
- 新增 PATCH /tasks/{id}/sort 更新排序

**Step 4: 运行全部测试**

```bash
pytest test_todo.py -v
```
Expected: 全部 PASS

**Step 5: Commit**

```bash
git add app.py test_todo.py && git commit -m "feat: SQLite 后端，新增字段 category/priority/due_date/note/link/sort_order"
```

---

## Phase 2: 全新前端

### Task 3: 创建独立前端文件

**Files:**
- Create: `static/index.html`
- Modify: `app.py` (挂载静态文件，更新根路由)

**Step 1: 创建 static/index.html**

完整前端页面，包含：
- 搜索栏 (Ctrl+K 聚焦)
- 新建任务卡片（折叠/展开，展开后显示分类/优先级/日期/提醒/备注/链接）
- 顶部 tab: 全部 / 进行中 / 已完成
- 分类侧边栏/顶栏快速筛选
- 任务卡片：优先级色条、分类徽章、截止倒计时、悬停操作按钮
- 底部统计栏：XP/等级/连续打卡/每日目标进度条
- 深色/浅色 CSS 变量，一键切换
- 拖拽排序 (HTML5 Drag API)
- 完成动画 (CSS animation + JS confetti)
- 删除动画 (slide out + fade)
- 空状态插画

CSS 约 200 行，JS 约 300 行，HTML 约 80 行。全部内嵌到 HTML 文件。

**Step 2: 更新 app.py 挂载**

```python
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory="static"), name="static")
```

根路由 `/` 改为重定向到 `/static/index.html`。

**Step 3: 浏览器测试**

```bash
python main.py
```
打开 http://127.0.0.1:8000 验证界面。

**Step 4: Commit**

```bash
git add static/index.html app.py && git commit -m "feat: 全新前端 — 搜索/筛选/排序/动画/深色模式"
```

---

## Phase 3: 桌面 & 托盘

### Task 4: PyWebView 桌面壳

**Files:**
- Create: `desktop.py`
- Modify: `main.py`

**Step 1: 创建 desktop.py**

```python
import threading
import webview
import uvicorn
from app import app, init_db

def start_server():
    init_db()
    uvicorn.run(app, host="127.0.0.1", port=18000, log_level="warning")

def main():
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    webview.create_window("我的待办", "http://127.0.0.1:18000",
                          width=420, height=680, min_size=(380, 520))
    webview.start()

if __name__ == "__main__":
    main()
```

**Step 2: 更新 main.py**

```python
import desktop
if __name__ == "__main__":
    desktop.main()
```

**Step 3: 验证启动**

```bash
python main.py
```
Expected: 出现原生桌面窗口，显示待办界面。

**Step 4: Commit**

```bash
git add desktop.py main.py && git commit -m "feat: PyWebView 桌面壳，原生窗口"
```

---

### Task 5: 系统托盘 & 后台提醒

**Files:**
- Modify: `desktop.py`

**Step 1: 添加托盘功能**

在 `desktop.py` 中加入：
- 定义 `TrayIcon` 类或函数，系统托盘菜单：[显示窗口] [退出]
- 关闭窗口时隐藏到托盘而非退出
- 定时器每 30s 检查提醒，弹出托盘通知
- 开机自启选项存储到 settings 表

**Step 2: 验证**

关闭窗口 → 确认托盘出现 → 右键退出。

**Step 3: Commit**

```bash
git add desktop.py && git commit -m "feat: 系统托盘，关闭隐藏，定时提醒"
```

---

## Phase 4: 奖励系统

### Task 6: 经验值 & 等级 & 连续打卡

**Files:**
- Create: `rewards.py`
- Modify: `app.py` (在完成/创建任务时调用 rewards)
- Modify: `static/index.html` (展示 XP/等级/打卡)

**Step 1: 创建 rewards.py**

```python
from database import get_db
from datetime import date

def get_setting(key: str) -> str:
    db = get_db()
    r = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    db.close()
    return r["value"] if r else ""

def set_setting(key: str, value: str):
    db = get_db()
    db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))
    db.commit()
    db.close()

def add_xp(amount: int):
    current = int(get_setting("xp") or "0")
    set_setting("xp", str(current + amount))

def check_streak():
    today = str(date.today())
    last = get_setting("last_streak_date")
    if last == today:
        return
    yesterday = str(date.today().replace(day=date.today().day - 1))
    streak = int(get_setting("streak") or "0")
    if last == yesterday:
        streak += 1
    else:
        streak = 1
    set_setting("streak", str(streak))
    set_setting("last_streak_date", today)

def get_level(xp: int) -> dict:
    level = xp // 100 + 1
    titles = {1:"新手", 3:"入门", 5:"效率达人", 10:"GTD大师", 20:"生产力之神"}
    title = "新手"
    for lv, t in sorted(titles.items(), reverse=True):
        if level >= lv:
            title = t
            break
    return {"level": level, "title": title, "xp": xp, "next": level * 100 - xp}

def check_achievements() -> list:
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM tasks WHERE completed=1").fetchone()[0]
    db.close()
    unlocked = eval(get_setting("achievements") or "[]")
    new = []
    checks = [
        ("首杀", "完成第一个任务", total >= 1),
        ("🦉 夜猫子", "连续3天打卡", int(get_setting("streak")) >= 3),
        ("💯 百人斩", "累计完成100项", total >= 100),
    ]
    for name, desc, cond in checks:
        if cond and name not in unlocked:
            unlocked.append(name)
            new.append(name)
    set_setting("achievements", str(unlocked))
    return new
```

**Step 2: 集成到 app.py**

在 `/tasks/{id}/complete` 中：
- 调用 `add_xp(10)` (有 due_date 加 15，有 reminder_at 加 20)
- 调用 `check_streak()`
- 调用 `check_achievements()`
- 返回额外字段 `{"xp_gained": 10, "new_achievements": [], "streak_days": 3}`

**Step 3: 前端展示**

在 `static/index.html` 底部统计栏显示 XP/等级/打卡/徽章。完成时播放粒子动画 + 徽章弹出。

**Step 4: Commit**

```bash
git add rewards.py app.py static/index.html && git commit -m "feat: 奖励系统 — XP/等级/连续打卡/成就徽章"
```

---

## Phase 5: 设置 & 导入导出

### Task 7: 设置 API & 导入导出

**Files:**
- Modify: `app.py` (新增 /settings, /export, /import 路由)
- Modify: `static/index.html` (设置面板、导入导出按钮)

**Step 1: 添加 API 路由**

```python
@app.get("/settings")
def get_settings():
    db = get_db()
    rows = db.execute("SELECT key, value FROM settings").fetchall()
    db.close()
    return {r["key"]: r["value"] for r in rows}

@app.put("/settings")
def update_settings(body: dict):
    for k, v in body.items():
        set_setting(k, str(v))
    return {"detail": "已保存"}

@app.get("/export")
def export_data():
    db = get_db()
    tasks = [dict(r) for r in db.execute("SELECT * FROM tasks ORDER BY sort_order").fetchall()]
    db.close()
    from fastapi.responses import StreamingResponse
    import json
    return StreamingResponse(
        iter([json.dumps(tasks, ensure_ascii=False, indent=2)]),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=todos-export.json"}
    )

@app.post("/import")
async def import_data(file: UploadFile):
    import json
    data = json.loads(await file.read())
    db = get_db()
    for task in data:
        db.execute("""INSERT OR REPLACE INTO tasks (...) VALUES (...)""", ...)
    db.commit()
    db.close()
    return {"detail": f"已导入 {len(data)} 项"}
```

**Step 2: 前端设置面板**

设置每日目标数、主题等。

**Step 3: Commit**

```bash
git add app.py static/index.html && git commit -m "feat: 设置 API + JSON 导入导出"
```

---

## Phase 6: 打包

### Task 8: PyInstaller 打包

**Step 1: 创建 spec 文件**

```bash
pyi-makespec --name todo --onefile --windowed --add-data "static:static" desktop.py
```

**Step 2: 修改 spec**

在 datas 中加入 static 目录。

**Step 3: 打包**

```bash
pyinstaller todo.spec
```

**Step 4: 验证**

```bash
dist/todo.exe
```
Expected: 窗口启动，功能正常。

**Step 5: Commit**

```bash
git add todo.spec && git commit -m "build: PyInstaller 打包配置"
```

---

## 实现顺序总结

| Phase | Task | 预计耗时 |
|-------|------|----------|
| 1 | 数据库模块 | 5 min |
| 1 | 后端 CRUD 重写 | 15 min |
| 2 | 全新前端 | 20 min |
| 3 | PyWebView 桌面 | 5 min |
| 3 | 系统托盘 | 10 min |
| 4 | 奖励系统 | 15 min |
| 5 | 设置 & 导入导出 | 10 min |
| 6 | 打包 | 10 min |

**总计约 90 分钟，建议一口气完成 Phase 1-3 先得到一个可用的桌面版，然后叠加 Phase 4-6。**
