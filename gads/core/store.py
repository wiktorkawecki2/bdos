"""Store — lokalna baza SQLite (cache, snapshoty, logi operacji)."""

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
            db_path = Path.home() / ".gads" / "store.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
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
            CREATE TABLE IF NOT EXISTS metric_snapshots (
                account_id TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT,
                period TEXT NOT NULL,
                metrics TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now')),
                UNIQUE(account_id, entity_type, entity_id, period)
            );
            CREATE TABLE IF NOT EXISTS op_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT,
                action TEXT NOT NULL,
                detail TEXT,
                source TEXT,
                duration_ms INTEGER,
                error TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            );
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
        data = json.loads(zlib.decompress(row["data"]))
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

    # --- Snapshoty ---

    def snapshot_save(self, account_id: str, entity_type: str,
                      entity_id: str | None, period: str, metrics: dict):
        self.conn.execute(
            """INSERT OR REPLACE INTO metric_snapshots
               (account_id, entity_type, entity_id, period, metrics)
               VALUES (?, ?, ?, ?, ?)""",
            (account_id, entity_type, entity_id, period, json.dumps(metrics))
        )
        self.conn.commit()

    def snapshot_get(self, account_id: str, entity_type: str,
                     entity_id: str | None, period: str) -> dict | None:
        row = self.conn.execute(
            """SELECT metrics FROM metric_snapshots
               WHERE account_id=? AND entity_type=? AND entity_id IS ? AND period=?""",
            (account_id, entity_type, entity_id, period)
        ).fetchone()
        return json.loads(row["metrics"]) if row else None

    def snapshot_list(self, account_id: str, entity_type: str,
                      entity_id: str | None = None) -> list[dict]:
        if entity_id:
            rows = self.conn.execute(
                """SELECT period, metrics FROM metric_snapshots
                   WHERE account_id=? AND entity_type=? AND entity_id=?
                   ORDER BY period DESC""",
                (account_id, entity_type, entity_id)
            ).fetchall()
        else:
            rows = self.conn.execute(
                """SELECT period, metrics FROM metric_snapshots
                   WHERE account_id=? AND entity_type=?
                   ORDER BY period DESC""",
                (account_id, entity_type)
            ).fetchall()
        return [{"period": r["period"], "metrics": json.loads(r["metrics"])} for r in rows]

    # --- Log ---

    def log(self, account_id: str | None, action: str, detail: str,
            source: str = "cli", duration_ms: int | None = None, error: str | None = None):
        self.conn.execute(
            """INSERT INTO op_log (account_id, action, detail, source, duration_ms, error)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (account_id, action, detail, source, duration_ms, error)
        )
        self.conn.commit()

    def log_list(self, account_id: str | None = None, action: str | None = None,
                 limit: int = 20) -> list[dict]:
        query = "SELECT * FROM op_log WHERE 1=1"
        params: list = []
        if account_id:
            query += " AND account_id = ?"
            params.append(account_id)
        if action:
            query += " AND action = ?"
            params.append(action)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    # --- SQL ---

    def sql(self, query: str, params: tuple = ()) -> list[dict]:
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows][:50]

    def close(self):
        self.conn.close()
