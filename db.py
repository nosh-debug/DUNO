"""Local SQLite storage for DUONO."""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "duono.db"


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                source_url TEXT DEFAULT '',
                course_type TEXT DEFAULT 'playlist',
                video_path TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS lessons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                url TEXT DEFAULT '',
                order_index INTEGER DEFAULT 0,
                target_date TEXT,
                notes TEXT DEFAULT '',
                completed_at TEXT,
                FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS segments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lesson_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                start_sec INTEGER DEFAULT 0,
                end_sec INTEGER DEFAULT 0,
                order_index INTEGER DEFAULT 0,
                FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lesson_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                done INTEGER DEFAULT 0,
                order_index INTEGER DEFAULT 0,
                FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER,
                lesson_id INTEGER,
                started_at TEXT NOT NULL,
                ended_at TEXT
            );
            CREATE TABLE IF NOT EXISTS app_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                active_course_id INTEGER
            );
            INSERT OR IGNORE INTO app_state (id) VALUES (1);
            """
        )
        _migrate(conn)


def _migrate(conn):
    """Upgrade old duono.db (paths → courses)."""
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    if "paths" in tables and "courses" not in tables:
        conn.execute("ALTER TABLE paths RENAME TO courses")
    if "courses" in tables:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(courses)").fetchall()}
        if "path_type" in cols and "course_type" not in cols:
            conn.execute("ALTER TABLE courses RENAME COLUMN path_type TO course_type")
        if "skill_tag" in cols:
            pass  # leave unused column
    if "lessons" in tables:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(lessons)").fetchall()}
        if "path_id" in cols and "course_id" not in cols:
            conn.execute("ALTER TABLE lessons RENAME COLUMN path_id TO course_id")
        for col, typ in [("target_date", "TEXT"), ("notes", "TEXT DEFAULT ''")]:
            if col not in cols:
                conn.execute(f"ALTER TABLE lessons ADD COLUMN {col} {typ}")
    if "stats" in tables and "app_state" not in tables:
        conn.execute(
            """CREATE TABLE app_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                active_course_id INTEGER
            )"""
        )
        row = conn.execute("SELECT * FROM stats WHERE id = 1").fetchone()
        if row:
            d = dict(row)
            conn.execute(
                "INSERT INTO app_state (id, active_course_id) VALUES (1, ?)",
                (d.get("active_path_id"),),
            )
    conn.commit()


def get_state() -> dict:
    with connect() as conn:
        row = conn.execute("SELECT * FROM app_state WHERE id = 1").fetchone()
        return dict(row) if row else {"active_course_id": None}


def list_courses() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT c.*,
                (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count,
                (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id AND l.completed_at IS NOT NULL) AS done_count
            FROM courses c ORDER BY c.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_course(course_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
        return dict(row) if row else None


def create_course(name: str, source_url: str = "", course_type: str = "playlist", video_path: str | None = None) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO courses (name, source_url, course_type, video_path, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, source_url, course_type, video_path, datetime.now().isoformat()),
        )
        cid = cur.lastrowid
        conn.execute("UPDATE app_state SET active_course_id = ? WHERE id = 1", (cid,))
        conn.commit()
        return cid


def set_active_course(course_id: int):
    with connect() as conn:
        conn.execute("UPDATE app_state SET active_course_id = ? WHERE id = 1", (course_id,))
        conn.commit()


def get_active_course_id() -> int | None:
    return get_state().get("active_course_id")


def delete_course(course_id: int):
    with connect() as conn:
        for lid in conn.execute("SELECT id FROM lessons WHERE course_id = ?", (course_id,)).fetchall():
            conn.execute("DELETE FROM segments WHERE lesson_id = ?", (lid[0],))
            conn.execute("DELETE FROM tasks WHERE lesson_id = ?", (lid[0],))
        conn.execute("DELETE FROM lessons WHERE course_id = ?", (course_id,))
        conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
        st = conn.execute("SELECT active_course_id FROM app_state WHERE id = 1").fetchone()
        if st and st["active_course_id"] == course_id:
            conn.execute("UPDATE app_state SET active_course_id = NULL WHERE id = 1")
        conn.commit()


def list_lessons(course_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM lessons WHERE course_id = ? ORDER BY order_index, id",
            (course_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_lesson(lesson_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        return dict(row) if row else None


def add_lesson(course_id: int, title: str, url: str = "", target_date: str | None = None) -> int:
    with connect() as conn:
        mx = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) FROM lessons WHERE course_id = ?",
            (course_id,),
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO lessons (course_id, title, url, order_index, target_date) VALUES (?, ?, ?, ?, ?)",
            (course_id, title, url, mx + 1, target_date),
        )
        conn.commit()
        return cur.lastrowid


def update_lesson(lesson_id: int, title: str, url: str, target_date: str | None, notes: str):
    with connect() as conn:
        conn.execute(
            "UPDATE lessons SET title = ?, url = ?, target_date = ?, notes = ? WHERE id = ?",
            (title, url, target_date or None, notes, lesson_id),
        )
        conn.commit()


def delete_lesson(lesson_id: int):
    with connect() as conn:
        conn.execute("DELETE FROM segments WHERE lesson_id = ?", (lesson_id,))
        conn.execute("DELETE FROM tasks WHERE lesson_id = ?", (lesson_id,))
        conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
        conn.commit()


def import_lessons_bulk(course_id: int, lines: list[str]) -> int:
    count = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        title, url = _parse_import_line(line)
        add_lesson(course_id, title, url)
        count += 1
    return count


def import_video_pairs(course_id: int, pairs: list[tuple[str, str]]) -> int:
    count = 0
    for title, url in pairs:
        if title.strip():
            add_lesson(course_id, title.strip(), (url or "").strip())
            count += 1
    return count


def clear_lessons(course_id: int):
    with connect() as conn:
        for row in conn.execute("SELECT id FROM lessons WHERE course_id = ?", (course_id,)).fetchall():
            lid = row[0]
            conn.execute("DELETE FROM segments WHERE lesson_id = ?", (lid,))
            conn.execute("DELETE FROM tasks WHERE lesson_id = ?", (lid,))
        conn.execute("DELETE FROM lessons WHERE course_id = ?", (course_id,))
        conn.commit()


def update_course_source_url(course_id: int, url: str):
    with connect() as conn:
        conn.execute("UPDATE courses SET source_url = ? WHERE id = ?", (url.strip(), course_id))
        conn.commit()


def _parse_import_line(line: str) -> tuple[str, str]:
    if "|" in line:
        parts = line.split("|", 1)
        return parts[0].strip(), parts[1].strip()
    if "\t" in line:
        parts = line.split("\t", 1)
        return parts[0].strip(), parts[1].strip()
    # title then url
    words = line.split()
    if len(words) >= 2 and words[-1].startswith("http"):
        return " ".join(words[:-1]), words[-1]
    return line, ""


def list_segments(lesson_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM segments WHERE lesson_id = ? ORDER BY order_index, id",
            (lesson_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_segment(lesson_id: int, title: str, start_sec: int, end_sec: int) -> int:
    with connect() as conn:
        mx = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) FROM segments WHERE lesson_id = ?",
            (lesson_id,),
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO segments (lesson_id, title, start_sec, end_sec, order_index) VALUES (?, ?, ?, ?, ?)",
            (lesson_id, title, start_sec, end_sec, mx + 1),
        )
        conn.commit()
        return cur.lastrowid


def delete_segment(segment_id: int):
    with connect() as conn:
        conn.execute("DELETE FROM segments WHERE id = ?", (segment_id,))
        conn.commit()


def list_tasks(lesson_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE lesson_id = ? ORDER BY order_index, id",
            (lesson_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_task(lesson_id: int, text: str) -> int:
    with connect() as conn:
        mx = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) FROM tasks WHERE lesson_id = ?",
            (lesson_id,),
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO tasks (lesson_id, text, order_index) VALUES (?, ?, ?)",
            (lesson_id, text, mx + 1),
        )
        conn.commit()
        return cur.lastrowid


def toggle_task(task_id: int, done: bool):
    with connect() as conn:
        conn.execute("UPDATE tasks SET done = ? WHERE id = ?", (1 if done else 0, task_id))
        conn.commit()


def delete_task(task_id: int):
    with connect() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()


def next_lesson(course_id: int) -> dict | None:
    for les in list_lessons(course_id):
        if not les["completed_at"]:
            return les
    return None


def complete_lesson(lesson_id: int) -> bool:
    with connect() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson or lesson["completed_at"]:
            return False
        conn.execute(
            "UPDATE lessons SET completed_at = ? WHERE id = ?",
            (datetime.now().isoformat(), lesson_id),
        )
        conn.commit()
        return True


def start_session(course_id: int | None, lesson_id: int | None = None) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO sessions (course_id, lesson_id, started_at) VALUES (?, ?, ?)",
            (course_id, lesson_id, datetime.now().isoformat()),
        )
        conn.commit()
        return cur.lastrowid


def end_session(session_id: int):
    with connect() as conn:
        conn.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?",
            (datetime.now().isoformat(), session_id),
        )
        conn.commit()


def get_open_session() -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None
