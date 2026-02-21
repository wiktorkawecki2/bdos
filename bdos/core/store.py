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
            db_path = Path.home() / ".bdos" / "store.db"
            # Migracja: ~/.gads/store.db → ~/.bdos/store.db
            old = Path.home() / ".gads" / "store.db"
            if old.exists() and not Path(db_path).exists():
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
                old.rename(db_path)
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
            CREATE TABLE IF NOT EXISTS account_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                entity_type TEXT,
                entity_name TEXT,
                detail TEXT,
                context TEXT,
                metrics_snapshot TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS account_insights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                category TEXT NOT NULL,
                insight_key TEXT NOT NULL,
                title TEXT NOT NULL,
                detail TEXT NOT NULL,
                evidence TEXT,
                confidence REAL DEFAULT 0.5,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now')),
                UNIQUE(account_id, insight_key)
            );
            CREATE INDEX IF NOT EXISTS idx_cache_account ON query_cache(account_id);
            CREATE INDEX IF NOT EXISTS idx_log_account ON op_log(account_id);
            CREATE INDEX IF NOT EXISTS idx_snapshots_account ON metric_snapshots(account_id, entity_type);
            CREATE INDEX IF NOT EXISTS idx_actions_account ON account_actions(account_id, action_type);
            CREATE INDEX IF NOT EXISTS idx_actions_date ON account_actions(account_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_insights_account ON account_insights(account_id);
            CREATE TABLE IF NOT EXISTS error_patterns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pattern TEXT NOT NULL UNIQUE,
                message TEXT NOT NULL,
                fix TEXT NOT NULL,
                occurrences INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now')),
                last_seen TEXT DEFAULT (datetime('now'))
            );
        """)
        self.conn.commit()
        self.error_seed()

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

    def snapshot_get_previous(self, account_id: str, entity_type: str,
                              entity_id: str | None, current_period: str) -> dict | None:
        """Znajdź najnowszy snapshot diagnostyczny STARSZY niż current_period."""
        row = self.conn.execute(
            """SELECT metrics FROM metric_snapshots
               WHERE account_id=? AND entity_type=? AND entity_id IS ?
               AND period < ? AND period LIKE 'diag_%'
               ORDER BY period DESC LIMIT 1""",
            (account_id, entity_type, entity_id, current_period)
        ).fetchone()
        return json.loads(row["metrics"]) if row else None

    # --- Log ---

    def log(self, account_id: str | None, action: str, detail: str,
            source: str = "cli", duration_ms: int | None = None,
            error: str | None = None) -> int | None:
        cursor = self.conn.execute(
            """INSERT INTO op_log (account_id, action, detail, source, duration_ms, error)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (account_id, action, detail, source, duration_ms, error)
        )
        self.conn.commit()
        return cursor.lastrowid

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

    # --- Actions (Learner) ---

    def action_record(self, account_id: str, action_type: str,
                      entity_type: str | None = None, entity_name: str | None = None,
                      detail: dict | None = None, context: dict | None = None,
                      metrics: dict | None = None) -> int:
        cursor = self.conn.execute(
            """INSERT INTO account_actions
               (account_id, action_type, entity_type, entity_name, detail, context, metrics_snapshot)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (account_id, action_type, entity_type, entity_name,
             json.dumps(detail, cls=_SafeEncoder) if detail else None,
             json.dumps(context, cls=_SafeEncoder) if context else None,
             json.dumps(metrics, cls=_SafeEncoder) if metrics else None)
        )
        self.conn.commit()
        return cursor.lastrowid

    def action_list(self, account_id: str, action_type: str | None = None,
                    days: int = 90, limit: int = 50) -> list[dict]:
        query = """SELECT * FROM account_actions
                   WHERE account_id = ? AND created_at >= datetime('now', ?)"""
        params: list = [account_id, f"-{days} days"]
        if action_type:
            query += " AND action_type = ?"
            params.append(action_type)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            for key in ("detail", "context", "metrics_snapshot"):
                if d.get(key):
                    d[key] = json.loads(d[key])
            result.append(d)
        return result

    def action_counts(self, account_id: str, days: int = 30) -> dict:
        rows = self.conn.execute(
            """SELECT action_type, COUNT(*) as cnt FROM account_actions
               WHERE account_id = ? AND created_at >= datetime('now', ?)
               GROUP BY action_type""",
            (account_id, f"-{days} days")
        ).fetchall()
        return {r["action_type"]: r["cnt"] for r in rows}

    def action_cleanup(self, months: int = 6):
        self.conn.execute(
            "DELETE FROM account_actions WHERE created_at < datetime('now', ?)",
            (f"-{months} months",)
        )
        self.conn.commit()

    # --- Insights (Learner) ---

    def insight_upsert(self, account_id: str, category: str, insight_key: str,
                       title: str, detail: str, evidence: dict | None = None,
                       confidence: float = 0.5):
        self.conn.execute(
            """INSERT INTO account_insights
               (account_id, category, insight_key, title, detail, evidence, confidence)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(account_id, insight_key) DO UPDATE SET
               title=excluded.title, detail=excluded.detail,
               evidence=excluded.evidence, confidence=excluded.confidence,
               updated_at=datetime('now')""",
            (account_id, category, insight_key, title, detail,
             json.dumps(evidence, cls=_SafeEncoder) if evidence else None,
             confidence)
        )
        self.conn.commit()

    def insight_list(self, account_id: str, category: str | None = None) -> list[dict]:
        query = "SELECT * FROM account_insights WHERE account_id = ?"
        params: list = [account_id]
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY confidence DESC, updated_at DESC"
        rows = self.conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d.get("evidence"):
                d["evidence"] = json.loads(d["evidence"])
            result.append(d)
        return result

    def insight_delete(self, account_id: str, insight_key: str):
        self.conn.execute(
            "DELETE FROM account_insights WHERE account_id = ? AND insight_key = ?",
            (account_id, insight_key)
        )
        self.conn.commit()

    # --- Error patterns ---

    def error_record(self, pattern: str, message: str, fix: str):
        """Zapisz wzorzec błędu (lub inkrementuj jeśli już istnieje)."""
        existing = self.conn.execute(
            "SELECT id FROM error_patterns WHERE pattern = ?", (pattern,)
        ).fetchone()
        if existing:
            self.conn.execute(
                """UPDATE error_patterns
                   SET occurrences = occurrences + 1, last_seen = datetime('now')
                   WHERE pattern = ?""",
                (pattern,)
            )
        else:
            self.conn.execute(
                """INSERT INTO error_patterns (pattern, message, fix)
                   VALUES (?, ?, ?)""",
                (pattern, message, fix)
            )
        self.conn.commit()

    def error_match(self, error_text: str) -> dict | None:
        """Szukaj znanego wzorca pasującego do błędu."""
        rows = self.conn.execute(
            "SELECT pattern, message, fix FROM error_patterns"
        ).fetchall()
        for row in rows:
            if row["pattern"] in error_text:
                return {"pattern": row["pattern"], "message": row["message"],
                        "fix": row["fix"]}
        return None

    def error_seed(self):
        """Wstaw pre-zdefiniowane wzorce błędów (dodaje brakujące)."""
        existing = {
            row["pattern"]
            for row in self.conn.execute(
                "SELECT pattern FROM error_patterns"
            ).fetchall()
        }

        seeds = [
            # --- Błędy API Google Ads ---
            ("field is not compatible",
             "Pole nie jest kompatybilne z innymi polami w zapytaniu",
             "Sprawdź czy pola w SELECT mogą być pobrane razem (segmenty + metryki). "
             "Patrz field_reference.json."),
            ("INVALID_ARGUMENT",
             "Nieprawidłowy argument w zapytaniu",
             "Sprawdź nazwy pól i format wartości. Enumy: UPPERCASE w cudzysłowach."),
            ("QUERY_ERROR",
             "Błąd składni GAQL",
             "Sprawdź składnię SELECT/FROM/WHERE. GAQL nie obsługuje OR ani !=."),
            ("AUTHORIZATION_ERROR",
             "Błąd połączenia z Google Ads API",
             "Sprawdź konfigurację wg instrukcji w README.md"),
            ("RESOURCE_EXHAUSTED",
             "Przekroczono limit zapytań API",
             "Poczekaj i spróbuj ponownie."),
            ("_micros BETWEEN",
             "Micros wymaga wartości × 1 000 000",
             "Pole _micros przechowuje kwoty × 1 000 000. Np. 100 PLN = 100000000."),
            # --- Częste błędy Claude (crash na świeżych maszynach) ---
            ("'QueryResult' object is not iterable",
             "QueryResult to nie lista — iteruj po .data",
             "Użyj: for row in result.data: ... (NIE: for row in result:)"),
            ("has no attribute 'days'",
             "DiagnosticReport nie ma atrybutu .days — użyj .period",
             "report.period (str), NIE report.days. Properties: report.high, report.medium, report.low"),
            ("has no attribute 'data'",
             "Finding nie ma atrybutu .data — użyj .raw_data",
             "finding.raw_data (dict), NIE finding.data"),
            ("has no attribute 'registry'",
             "BdosContext nie ma atrybutu .registry — użyj .reg",
             "ctx.reg (NIE ctx.registry). Pola: ctx.client, ctx.engine, ctx.store, ctx.learner, ctx.account"),
            ("charmap",
             "Błąd kodowania polskich znaków na Windows",
             "Dodaj na początku skryptu: import sys; sys.stdout.reconfigure(encoding='utf-8'). "
             "Uruchamiaj z PYTHONIOENCODING=utf-8."),
            ("codec can't encode",
             "Błąd kodowania polskich znaków na Windows",
             "Dodaj na początku skryptu: import sys; sys.stdout.reconfigure(encoding='utf-8'). "
             "Uruchamiaj z PYTHONIOENCODING=utf-8."),
            ("must appear in SELECT",
             "Pole z WHERE musi być też w SELECT",
             "GAQL wymaga, żeby każde pole użyte w WHERE było też w SELECT. Dodaj brakujące pole."),
            ("OR is not supported",
             "GAQL nie obsługuje OR w WHERE",
             "Zrób osobne zapytania dla każdego warunku i połącz wyniki w Pythonie."),
        ]
        added = 0
        for pattern, message, fix in seeds:
            if pattern not in existing:
                self.conn.execute(
                    "INSERT INTO error_patterns (pattern, message, fix) VALUES (?, ?, ?)",
                    (pattern, message, fix)
                )
                added += 1
        if added:
            self.conn.commit()

    # --- SQL ---

    def sql(self, query: str, params: tuple = ()) -> list[dict]:
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows][:50]

    def close(self):
        self.conn.close()
