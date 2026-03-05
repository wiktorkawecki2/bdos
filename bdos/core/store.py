"""Store — lokalna baza SQLite (cache zapytań)."""

import hashlib
import json
import sqlite3
import zlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path


class _SafeEncoder(json.JSONEncoder):
    """JSON encoder odporny na protobuf typy (RepeatedScalarContainer itp.)."""
    def default(self, obj):
        if hasattr(obj, '__iter__'):
            try:
                return list(obj)
            except TypeError:
                pass
        return str(obj)


@dataclass
class CacheEntry:
    data: list[dict]
    from_cache: bool
    created_at: str


class Store:
    def __init__(self, db_path: str | Path | None = None):
        if db_path is None:
            db_path = Path.home() / ".bdos" / "store.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), timeout=10)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS query_cache (
                key TEXT PRIMARY KEY,
                account_id TEXT NOT NULL,
                gaql TEXT NOT NULL,
                date_from TEXT,
                date_to TEXT,
                rows INTEGER,
                data BLOB,
                created_at TEXT DEFAULT (datetime('now')),
                ttl_hours INTEGER DEFAULT 24
            );
            CREATE INDEX IF NOT EXISTS idx_cache_account ON query_cache(account_id);
        """)
        self.conn.commit()

    # --- Cache ---

    def _cache_key(self, account_id: str, gaql: str, date_from: str, date_to: str) -> str:
        raw = f"{account_id}|{gaql}|{date_from}|{date_to}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def cache_get(self, account_id: str, gaql: str,
                  date_from: str, date_to: str) -> CacheEntry | None:
        key = self._cache_key(account_id, gaql, date_from, date_to)
        row = self.conn.execute(
            "SELECT data, created_at, ttl_hours FROM query_cache WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        created = datetime.fromisoformat(row["created_at"])
        if datetime.now() - created > timedelta(hours=row["ttl_hours"]):
            self.conn.execute("DELETE FROM query_cache WHERE key = ?", (key,))
            self.conn.commit()
            return None
        try:
            data = json.loads(zlib.decompress(row["data"]))
        except (zlib.error, json.JSONDecodeError):
            self.conn.execute("DELETE FROM query_cache WHERE key = ?", (key,))
            self.conn.commit()
            return None
        return CacheEntry(data=data, from_cache=True, created_at=row["created_at"])

    def cache_put(self, account_id: str, gaql: str,
                  date_from: str, date_to: str,
                  data: list[dict], ttl_hours: int = 24):
        key = self._cache_key(account_id, gaql, date_from, date_to)
        compressed = zlib.compress(json.dumps(data, cls=_SafeEncoder).encode())
        self.conn.execute(
            """INSERT OR REPLACE INTO query_cache
               (key, account_id, gaql, date_from, date_to, rows, data, ttl_hours)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (key, account_id, gaql, date_from, date_to, len(data), compressed, ttl_hours)
        )
        self.conn.commit()

    def cache_clear(self, account_id: str | None = None):
        if account_id:
            self.conn.execute("DELETE FROM query_cache WHERE account_id = ?", (account_id,))
        else:
            self.conn.execute("DELETE FROM query_cache")
        self.conn.commit()

    def cache_stats(self) -> dict:
        row = self.conn.execute(
            "SELECT COUNT(*) as cnt, COALESCE(SUM(rows), 0) as total_rows FROM query_cache"
        ).fetchone()
        return {"entries": row["cnt"], "total_rows": row["total_rows"]}

    def cache_vacuum(self, max_age_days: int = 7):
        """Usuń wpisy starsze niż max_age_days (orfany z LAST_X_DAYS itp.)."""
        self.conn.execute(
            "DELETE FROM query_cache WHERE created_at < datetime('now', ?)",
            (f"-{max_age_days} days",),
        )
        self.conn.execute("VACUUM")
        self.conn.commit()

    # --- SQL (internal only) ---

    def _sql(self, query: str, params: tuple = ()) -> list[dict]:
        """Wykonaj surowe zapytanie SQL — tylko do użytku wewnętrznego."""
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows][:50]

    def close(self):
        self.conn.close()
