"""One local workspace. SQLite holds extracted passages, optional vectors and runs."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@contextmanager
def database():
    path = Path(os.environ.get("HOLO_DATA", ROOT / "data"))
    path.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path / "hololab.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, pages INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS passages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            page INTEGER, body TEXT NOT NULL, vector TEXT);
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT DEFAULT CURRENT_TIMESTAMP,
            result TEXT NOT NULL);
        """)
    text = (ROOT / "examples/guide.txt").read_text(encoding="utf-8")
    add_document("guide", "Holography primer", 1,
                 [(1, p.strip()) for p in text.strip().split("\n\n")])


def add_document(key, name, pages, chunks):
    with database() as db:
        inserted = db.execute("INSERT OR IGNORE INTO documents VALUES(?,?,?)",
                              (key, name, pages)).rowcount
        if inserted:
            db.executemany("INSERT INTO passages(doc,page,body) VALUES(?,?,?)",
                           ((key, page, body) for page, body in chunks))
        return bool(inserted)


def documents():
    with database() as db:
        rows = db.execute("""
        SELECT d.*, COUNT(p.id) AS chunks, COUNT(p.vector) AS indexed
        FROM documents d JOIN passages p ON d.id=p.doc GROUP BY d.id
        ORDER BY d.rowid DESC""")
        return [dict(row) for row in rows]


def passages(doc=None):
    with database() as db:
        rows = db.execute("""
        SELECT p.id, d.name, p.doc, p.page, p.body, p.vector FROM passages p
        JOIN documents d ON d.id=p.doc WHERE ? IS NULL OR p.doc=? ORDER BY p.id""",
                          (doc, doc))
        return [dict(row) for row in rows]


def remove_document(key):
    with database() as db:
        return db.execute("DELETE FROM documents WHERE id=? AND id!='guide'", (key,)).rowcount


def save_run(result):
    with database() as db:
        row = db.execute("INSERT INTO runs(result) VALUES(?)", (json.dumps(result),))
        db.execute("DELETE FROM runs WHERE id <= ?", (row.lastrowid - 100,))
        return get_run_from(db, row.lastrowid)


def get_run_from(db, run_id):
    row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if row:
        return {"id": row["id"], "created": row["created"] + "Z", **json.loads(row["result"])}


def get_run(run_id):
    with database() as db:
        return get_run_from(db, run_id)


def history():
    with database() as db:
        rows = db.execute("SELECT * FROM runs ORDER BY id DESC")
        results = []
        for row in rows:
            r = json.loads(row["result"])
            results.append({"id": row["id"], "created": row["created"]+"Z",
                            "steps": r["steps"], "seed": r["seed"], "budget_kb": r["budget_kb"],
                            "outage_rate": r["adaptive"]["outage_rate"]})
        return results
