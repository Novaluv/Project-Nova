"""Local project notes, conversation history and reversible edits."""
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


def data_dir():
    path = Path(os.environ.get('PROJECT_NOVA_HOME', Path(__file__).resolve().parent / 'data'))
    path.mkdir(parents=True, exist_ok=True)
    return path


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "mentor.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS messages
              (id INTEGER PRIMARY KEY, project TEXT, role TEXT, body TEXT, created REAL);
            CREATE TABLE IF NOT EXISTS notes
              (id INTEGER PRIMARY KEY, project TEXT, title TEXT, body TEXT, source TEXT,
               UNIQUE(project,title));
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS edits
              (id INTEGER PRIMARY KEY, project TEXT, path TEXT, before BLOB, after BLOB,
               undone INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS tasks
              (id TEXT PRIMARY KEY, project TEXT, prompt TEXT, state TEXT, details TEXT, updated REAL);
            CREATE TABLE IF NOT EXISTS feedback
              (id INTEGER PRIMARY KEY, text TEXT, label TEXT);
            CREATE TABLE IF NOT EXISTS threads
              (id TEXT PRIMARY KEY, project TEXT, title TEXT, created REAL);
            """)
            if "thread" not in {r["name"] for r in db.execute("PRAGMA table_info(messages)")}:
                db.execute("ALTER TABLE messages ADD COLUMN thread TEXT")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def setting(self, key, default=""):
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key, value):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))

    def message(self, project, role, body):
        thread = self.current_thread(project)
        with self.connect() as db:
            db.execute("INSERT INTO messages(project,role,body,created,thread) VALUES (?,?,?,?,?)",
                       (project, role, body, time.time(), thread))
            if role == "user":
                db.execute("UPDATE threads SET title=? WHERE id=? AND title='New chat'",
                           (body.replace("\n", " ")[:55], thread))

    def history(self, project, limit=16):
        thread = self.current_thread(project)
        with self.connect() as db:
            rows = db.execute("SELECT id,role,body FROM messages WHERE project=? AND thread=? ORDER BY id DESC LIMIT ?",
                              (project, thread, limit)).fetchall()
        return [dict(row) for row in reversed(rows)]

    def rename_thread(self, project, thread, title):
        title = " ".join(str(title).split())[:100]
        if not title:
            raise ValueError("Enter a chat title.")
        with self.connect() as db:
            changed = db.execute("UPDATE threads SET title=? WHERE project=? AND id=?",
                                 (title, project, thread)).rowcount
            if not changed:
                raise ValueError("Chat not found.")

    def edit_message(self, project, message_id, body):
        body = str(body).strip()
        if not body or len(body) > 30000:
            raise ValueError("Enter a message of up to 30,000 characters.")
        thread = self.current_thread(project)
        with self.connect() as db:
            changed = db.execute(
                "UPDATE messages SET body=? WHERE id=? AND project=? AND thread=? AND role='user'",
                (body, message_id, project, thread)).rowcount
            if not changed:
                raise ValueError("User message not found in this chat.")

    def current_thread(self, project):
        key = "thread:" + project
        with self.connect() as db:
            # Serialize first access when multiple browser requests arrive together.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            if row:
                return row[0]
            current = uuid.uuid4().hex
            db.execute("INSERT INTO threads VALUES (?,?,?,?)", (current, project, "New chat", time.time()))
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, current))
            db.execute("UPDATE messages SET thread=? WHERE project=? AND thread IS NULL", (current, project))
        return current

    def new_thread(self, project):
        current = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO threads VALUES (?,?,?,?)", (current, project, "New chat", time.time()))
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", ("thread:" + project, current))
        return current

    def threads(self, project):
        with self.connect() as db:
            return [dict(r) for r in db.execute(
                "SELECT id,title FROM threads WHERE project=? ORDER BY created DESC LIMIT 50", (project,))]

    def select_thread(self, project, thread):
        with self.connect() as db:
            if not db.execute("SELECT 1 FROM threads WHERE project=? AND id=?", (project, thread)).fetchone():
                raise ValueError("Chat not found.")
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", ("thread:" + project, thread))

    def clear_history(self, project):
        thread = self.current_thread(project)
        with self.connect() as db:
            db.execute("DELETE FROM messages WHERE project=? AND thread=?", (project, thread))

    def note(self, project, title, body, source=""):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO notes(project,title,body,source) VALUES (?,?,?,?)",
                       (project, title[:160], body[:16000], source[:1000]))

    def notes(self, project):
        with self.connect() as db:
            rows = db.execute("SELECT title,body,source FROM notes WHERE project=? ORDER BY id DESC",
                              (project,)).fetchall()
        return [dict(row) for row in rows]

    def save_edit(self, project, path, before, after):
        with self.connect() as db:
            cursor = db.execute("INSERT INTO edits(project,path,before,after) VALUES (?,?,?,?)",
                                (project, path, before, after))
            return cursor.lastrowid

    def last_edit(self, project):
        with self.connect() as db:
            row = db.execute("SELECT * FROM edits WHERE project=? AND undone=0 ORDER BY id DESC LIMIT 1",
                             (project,)).fetchone()
        return dict(row) if row else None

    def mark_undone(self, edit_id):
        with self.connect() as db:
            db.execute("UPDATE edits SET undone=1 WHERE id=?", (edit_id,))

    def task(self, task_id, project, prompt, state, details):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,?,?,?)",
                       (task_id, project, prompt, state, json.dumps(details), time.time()))

    def tasks(self, project):
        with self.connect() as db:
            return [dict(r) for r in db.execute(
                "SELECT id,prompt,state,details,updated FROM tasks WHERE project=? ORDER BY updated DESC LIMIT 20",
                (project,))]

    def task_prompt(self, project, task_id):
        with self.connect() as db:
            row = db.execute("SELECT prompt,state FROM tasks WHERE project=? AND id=?", (project, task_id)).fetchone()
            if not row or row["state"] not in ("Failed", "Stopped"):
                raise ValueError("Only interrupted or failed tasks can be retried.")
            return row["prompt"]

    def feedback(self, text, label):
        with self.connect() as db:
            db.execute("INSERT INTO feedback(text,label) VALUES (?,?)", (text[:4000], label))

    def examples(self):
        with self.connect() as db:
            return [(r["text"], r["label"]) for r in db.execute("SELECT * FROM feedback ORDER BY id")]

