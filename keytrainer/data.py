import json
import os
import sqlite3
from pathlib import Path


class Store:
    def __init__(self, path=None):
        folder = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"dno-keytrainer"
        if path is None:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path or folder/"trainer.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] > 3:
            raise ValueError("База создана более новой версией программы")
        self.db.executescript("""
        BEGIN;
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE,class TEXT DEFAULT '',settings TEXT DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY,title TEXT NOT NULL,layout TEXT NOT NULL,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users,stamp TEXT DEFAULT CURRENT_TIMESTAMP,
            title TEXT,layout TEXT,mode TEXT,metrics TEXT,missed TEXT,ngrams TEXT);
        CREATE TABLE IF NOT EXISTS assignments(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users,title TEXT,body TEXT,goal REAL,done INTEGER DEFAULT 0);
        INSERT INTO users(name) SELECT 'Ученик' WHERE NOT EXISTS(SELECT 1 FROM users);
        CREATE TABLE IF NOT EXISTS imports(digest TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS classroom_accounts(uid INTEGER PRIMARY KEY REFERENCES users ON DELETE CASCADE,identity TEXT UNIQUE NOT NULL,digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS classroom_receipts(uid INTEGER REFERENCES users ON DELETE CASCADE,attempt TEXT NOT NULL,assignment INTEGER NOT NULL,PRIMARY KEY(uid,attempt));
        CREATE TABLE IF NOT EXISTS classroom_outbox(attempt TEXT PRIMARY KEY,uid INTEGER REFERENCES users ON DELETE CASCADE,server_key TEXT NOT NULL,identity TEXT NOT NULL,payload TEXT NOT NULL);
        PRAGMA user_version=3;
        COMMIT;
        """)

    def users(self):
        return self.db.execute("SELECT * FROM users ORDER BY name").fetchall()

    def settings(self, uid, changes=None):
        prefs = json.loads(self.db.execute("SELECT settings FROM users WHERE id=?", (uid,)).fetchone()[0])
        if changes:
            prefs.update(changes)
            with self.db:
                self.db.execute("UPDATE users SET settings=? WHERE id=?", (json.dumps(prefs), uid))
        return prefs

    def save(self, uid, title, layout, mode, session, assignment=None, next_id=None, checkpoint=None):
        metrics = session.metrics()
        metrics["samples"] = {k:v.summary() for k,v in session.samples.items()}
        with self.db:
            if checkpoint is not None:
                self.db.execute("DELETE FROM sessions WHERE uid=? AND id=?", (uid,checkpoint))
            row = self.db.execute("INSERT INTO sessions(uid,title,layout,mode,metrics,missed,ngrams) VALUES(?,?,?,?,?,?,?)",
                            (uid,title,layout,mode,json.dumps(metrics),json.dumps(session.missed),json.dumps(session.ngrams)))
            if assignment and metrics["completed"]:
                self.db.execute("UPDATE assignments SET done=1 WHERE id=? AND uid=? AND goal<=?",
                                (assignment,uid,metrics["first"] or 0))
            if next_id is not None:
                prefs = self.settings(uid)
                prefs["next_id"] = next_id
                self.db.execute("UPDATE users SET settings=? WHERE id=?", (json.dumps(prefs),uid))
        metrics["id"] = row.lastrowid
        return metrics

    def history(self, uid=None):
        sql = """SELECT sessions.*,users.name FROM sessions JOIN users ON uid=users.id"""
        rows = self.db.execute(sql + (" WHERE uid=?" if uid is not None else "") + " ORDER BY sessions.id",
                               (uid,) if uid is not None else ())
        return [dict(dict(r), metrics=json.loads(r["metrics"]), missed=json.loads(r["missed"]),
                     ngrams=json.loads(r["ngrams"])) for r in rows]
