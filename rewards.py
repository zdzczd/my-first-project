from datetime import date
from database import get_db


def _get(key: str) -> str:
    db = get_db()
    r = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    db.close()
    return r["value"] if r else ""


def _set(key: str, value: str):
    db = get_db()
    db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))
    db.commit()
    db.close()


def add_xp(amount: int):
    current = int(_get("xp") or "0")
    _set("xp", str(current + amount))


def check_streak():
    today = str(date.today())
    last = _get("last_streak_date")
    if last == today:
        return
    from datetime import timedelta
    yesterday = str(date.today() - timedelta(days=1))
    streak = int(_get("streak") or "0")
    if last == yesterday:
        streak += 1
    else:
        streak = 1
    _set("streak", str(streak))
    _set("last_streak_date", today)


def get_level(xp: int) -> dict:
    level = xp // 100 + 1
    titles = {1: "新手", 3: "入门", 5: "效率达人", 10: "GTD大师", 20: "生产力之神"}
    title = "新手"
    for lv, t in sorted(titles.items(), reverse=True):
        if level >= lv:
            title = t
            break
    return {"level": level, "title": title, "xp": xp, "next_xp": level * 100 - xp}


def check_achievements() -> list:
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM tasks WHERE completed=1").fetchone()[0]
    streak = int(_get("streak") or "0")
    db.close()
    unlocked = eval(_get("achievements") or "[]")
    new = []
    checks = [
        ("🥇 首杀", "完成第一个任务", total >= 1),
        ("🔥 坚持 3 天", "连续打卡3天", streak >= 3),
        ("🔥 坚持 7 天", "连续打卡7天", streak >= 7),
        ("💯 百人斩", "累计完成100项", total >= 100),
        ("🎯 神射手", "累计完成50项", total >= 50),
        ("🚀 效率翻倍", "累计完成25项", total >= 25),
    ]
    for name, desc, cond in checks:
        if cond and name not in unlocked:
            unlocked.append(name)
            new.append(name)
    _set("achievements", str(unlocked))
    return new
