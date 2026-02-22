"""CoreLearner — uczenie się z błędów API (wzorce, fixy, zapobieganie)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bdos.core.store import Store


class CoreLearner:
    """Uczenie się z błędów API — wzorce, fixy, zapobieganie."""

    def __init__(self, store: Store):
        self.store = store

    def record(self, pattern: str, message: str, fix: str):
        """Zapisz wzorzec błędu (lub inkrementuj jeśli już istnieje)."""
        existing = self.store.conn.execute(
            "SELECT id FROM error_patterns WHERE pattern = ?", (pattern,)
        ).fetchone()
        if existing:
            self.store.conn.execute(
                """UPDATE error_patterns
                   SET occurrences = occurrences + 1, last_seen = datetime('now')
                   WHERE pattern = ?""",
                (pattern,)
            )
        else:
            self.store.conn.execute(
                """INSERT INTO error_patterns (pattern, message, fix)
                   VALUES (?, ?, ?)""",
                (pattern, message, fix)
            )
        self.store.conn.commit()

    def match(self, error_text: str) -> dict | None:
        """Szukaj znanego wzorca pasującego do błędu."""
        rows = self.store.conn.execute(
            "SELECT pattern, message, fix FROM error_patterns"
        ).fetchall()
        for row in rows:
            if row["pattern"] in error_text:
                return {"pattern": row["pattern"], "message": row["message"],
                        "fix": row["fix"]}
        return None

    def seed(self):
        """Wstaw pre-zdefiniowane wzorce błędów (dodaje brakujące)."""
        existing = {
            row["pattern"]
            for row in self.store.conn.execute(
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
             "ctx.reg (NIE ctx.registry). Pola: ctx.client, ctx.engine, ctx.store, ctx.account_learner, ctx.core_learner, ctx.account"),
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
                self.store.conn.execute(
                    "INSERT INTO error_patterns (pattern, message, fix) VALUES (?, ?, ?)",
                    (pattern, message, fix)
                )
                added += 1
        if added:
            self.store.conn.commit()
