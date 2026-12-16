"""Persistent, atomic trial quota. No message contents or credentials stored."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

class TrialQuota:
    LIMIT = 5
    DAILY_LIMIT = 100

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS user_usage (
                    telegram_user_id INTEGER PRIMARY KEY,
                    message_count INTEGER NOT NULL CHECK(message_count BETWEEN 0 AND 5)
                );
                CREATE TABLE IF NOT EXISTS daily_usage (
                    day TEXT PRIMARY KEY,
                    message_count INTEGER NOT NULL CHECK(message_count BETWEEN 0 AND 100)
                );
                CREATE TABLE IF NOT EXISTS accepted_updates (
                    telegram_user_id INTEGER NOT NULL,
                    update_id INTEGER NOT NULL,
                    PRIMARY KEY (telegram_user_id, update_id)
                );
            """)
        self.path.chmod(0o600)

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def remaining(self, uid):
        with closing(self.connect()) as db:
            row = db.execute("SELECT message_count FROM user_usage WHERE telegram_user_id=?", (uid,)).fetchone()
            return self.LIMIT - (row[0] if row else 0)

    def reserve(self, uid, update_id):
        """Return (allowed, remaining); -1 global cap, -2 duplicate update.
        Charge before dispatch, including ambiguous delivery/service failures.
        """
        day = datetime.now(timezone.utc).date().isoformat()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT message_count FROM user_usage WHERE telegram_user_id=?", (uid,)).fetchone()
            used = row[0] if row else 0
            if db.execute("SELECT 1 FROM accepted_updates WHERE telegram_user_id=? AND update_id=?", (uid, update_id)).fetchone():
                return False, -2
            if used >= self.LIMIT:
                return False, 0
            row = db.execute("SELECT message_count FROM daily_usage WHERE day=?", (day,)).fetchone()
            if row and row[0] >= self.DAILY_LIMIT:
                return False, -1
            db.execute("INSERT INTO user_usage VALUES (?, 1) ON CONFLICT(telegram_user_id) DO UPDATE SET message_count=message_count+1", (uid,))
            db.execute("INSERT INTO daily_usage VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET message_count=message_count+1", (day,))
            db.execute("INSERT INTO accepted_updates VALUES (?, ?)", (uid, update_id))
            return True, self.LIMIT - used - 1
