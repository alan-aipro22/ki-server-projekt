"""Job-Queue in SQLite. Ein Job = ein Video oder eine Idee."""
import sqlite3
import threading
import time

_lock = threading.Lock()

# Status: wartet -> laeuft -> fertig (wartet auf Freigabe) -> freigegeben | abgelehnt
#         fehler
#         idee (nur gemerkt, wartet auf den Skript-Generator aus Phase 3)


class Jobs:
    def __init__(self, pfad):
        self.db = sqlite3.connect(pfad, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            name TEXT,
            topic TEXT,
            status TEXT NOT NULL,
            chat_id INTEGER,
            result TEXT,
            info TEXT,
            created REAL,
            updated REAL)""")
        # Nach einem Neustart: halbfertige Jobs von vorn beginnen
        self._run("UPDATE jobs SET status='wartet' WHERE status='laeuft'")

    def _run(self, sql, args=()):
        with _lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur

    def neu(self, kind, chat_id, name=None, topic=None, status="wartet"):
        now = time.time()
        cur = self._run(
            "INSERT INTO jobs (kind,name,topic,status,chat_id,created,updated)"
            " VALUES (?,?,?,?,?,?,?)",
            (kind, name, topic, status, chat_id, now, now))
        return cur.lastrowid

    def setze(self, job_id, status, result=None, info=None, name=None):
        self._run("UPDATE jobs SET status=?, result=COALESCE(?,result),"
                  " name=COALESCE(?,name), info=?, updated=? WHERE id=?",
                  (status, result, name, info, time.time(), job_id))

    def hole(self, job_id):
        with _lock:
            return self.db.execute("SELECT * FROM jobs WHERE id=?",
                                   (job_id,)).fetchone()

    def naechster(self):
        """Ältesten wartenden Render-Job holen und als laufend markieren."""
        with _lock:
            row = self.db.execute(
                "SELECT * FROM jobs WHERE kind IN ('render','skript')"
                " AND status='wartet'"
                " ORDER BY id LIMIT 1").fetchone()
            if row:
                self.db.execute("UPDATE jobs SET status='laeuft', updated=?"
                                " WHERE id=?", (time.time(), row["id"]))
                self.db.commit()
            return row

    def letzte(self, n=10, kind=None):
        with _lock:
            if kind:
                return self.db.execute(
                    "SELECT * FROM jobs WHERE kind=? ORDER BY id DESC LIMIT ?",
                    (kind, n)).fetchall()
            return self.db.execute(
                "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (n,)).fetchall()
