import sqlite3
import os
from datetime import date

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "todos.db")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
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
