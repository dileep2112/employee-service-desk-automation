import os, sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees(employee_id TEXT PRIMARY KEY, name TEXT NOT NULL, department TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT UNIQUE,
 employee_id TEXT NOT NULL REFERENCES employees, category TEXT, description TEXT, priority TEXT,
 status TEXT DEFAULT 'Open', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS leave_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,
 employee_id TEXT NOT NULL REFERENCES employees, leave_type TEXT, start_date TEXT, end_date TEXT,
 days INTEGER, reason TEXT, status TEXT DEFAULT 'Pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS onboarding(employee_id TEXT PRIMARY KEY REFERENCES employees,
 information INTEGER DEFAULT 1, documents INTEGER DEFAULT 0, equipment INTEGER DEFAULT 0,
 accounts INTEGER DEFAULT 0, orientation INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS workflow_history(id INTEGER PRIMARY KEY AUTOINCREMENT, entity TEXT, event TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""

@contextmanager
def connect():
    path = Path(os.getenv("DATABASE_PATH", "data/servicedesk.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:  # commits, or rolls back on error
            yield con
    finally:
        con.close()

def init_db():
    with connect() as con:
        con.executescript(SCHEMA)
