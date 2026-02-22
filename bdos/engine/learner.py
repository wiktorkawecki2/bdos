"""AccountLearner — logowanie akcji i historia użytkowania konta.

Zapisuje jakie analizy i zapytania były robione per konto.
Historia zmian na koncie (kto co zmienił) → Google Ads Change History
(entity="change_history" w QueryEngine).
"""

from datetime import datetime

from bdos.core.store import Store

# Wszystkie dostępne typy analiz (referencja do wykrywania luk)
AVAILABLE_ANALYSES = {
    "analyze_search_terms": "Przegląd fraz wyszukiwania",
    "analyze_geo": "Analiza lokalizacji",
    "analyze_quality_score": "Quality Score",
    "analyze_rsa": "Przegląd reklam RSA",
    "analyze_competitors": "Analiza aukcji (konkurencja)",
    "analyze_bid_strategy": "Ocena strategii bidowania",
    "analyze_budget_pacing": "Pacing budżetowy",
    "analyze_device": "Wyniki per urządzenie",
    "analyze_schedule": "Wyniki per pora dnia/dzień tygodnia",
    "analyze_audience": "Wyniki per segment odbiorców",
    "analyze_pricing": "Analiza cenowa (Price Panda)",
}

# Typy akcji uznawane za analizy (do śledzenia dat)
ANALYSIS_TYPES = set(AVAILABLE_ANALYSES.keys()) | {"diagnose"}

# Przerwa (dni) po której sugerujemy ponowną analizę
PERIODIC_REVIEW_DAYS = 14


class AccountLearner:
    """Loguje akcje na koncie i generuje sugestie co jeszcze sprawdzić."""

    def __init__(self, store: Store):
        self.store = store

    # ------------------------------------------------------------------ #
    #  Recording
    # ------------------------------------------------------------------ #

    def record(self, account_id: str, action_type: str,
               entity_type: str | None = None, entity_name: str | None = None,
               detail: dict | None = None, context: dict | None = None,
               metrics: dict | None = None) -> int:
        """Zapisz akcję użytkownika na koncie."""
        return self.store.action_record(
            account_id, action_type, entity_type, entity_name,
            detail, context, metrics,
        )

    # ------------------------------------------------------------------ #
    #  Historia
    # ------------------------------------------------------------------ #

    def get_history(self, account_id: str, action_type: str | None = None,
                    days: int = 90, limit: int = 50) -> list[dict]:
        """Pobierz historię akcji na koncie."""
        return self.store.action_list(account_id, action_type, days, limit)

    def get_action_counts(self, account_id: str, days: int = 30) -> dict:
        """Ile akcji per typ w ostatnich N dniach."""
        return self.store.action_counts(account_id, days)

    def get_last_analysis_dates(self, account_id: str) -> dict:
        """Daty ostatnich analiz per typ."""
        actions = self.store.action_list(account_id, days=365, limit=500)
        last_dates: dict[str, str] = {}
        for a in actions:
            atype = a["action_type"]
            if atype in ANALYSIS_TYPES and atype not in last_dates:
                last_dates[atype] = a["created_at"][:10]  # YYYY-MM-DD
        return last_dates

    # ------------------------------------------------------------------ #
    #  Sugestie
    # ------------------------------------------------------------------ #

    def get_suggestions(self, account_id: str) -> list[dict]:
        """Sugestie: analizy nie robione lub dawno nie sprawdzane."""
        suggestions: list[dict] = []
        last_dates = self.get_last_analysis_dates(account_id)
        counts = self.get_action_counts(account_id, days=30)
        now = datetime.now()

        # Analizy dawno nie robione
        for atype, label in AVAILABLE_ANALYSES.items():
            if atype in last_dates:
                last = datetime.fromisoformat(last_dates[atype])
                days_ago = (now - last).days
                if days_ago > PERIODIC_REVIEW_DAYS:
                    suggestions.append({
                        "priority": "medium",
                        "title": f"{label} — nie sprawdzane od {days_ago} dni",
                    })

        # Analizy nigdy nie robione
        done_types = set(counts.keys()) | set(last_dates.keys())
        for atype, label in AVAILABLE_ANALYSES.items():
            if atype not in done_types:
                suggestions.append({
                    "priority": "low",
                    "title": f"{label} — jeszcze nie próbowane",
                })

        # Sortuj: medium → low
        priority_order = {"high": 0, "medium": 1, "low": 2}
        suggestions.sort(key=lambda s: priority_order.get(s["priority"], 9))

        return suggestions

    # ------------------------------------------------------------------ #
    #  Kontekst dla Claude
    # ------------------------------------------------------------------ #

    def get_account_context(self, account_id: str) -> str:
        """Sformatowany kontekst konta — historia akcji i sugestie."""
        lines: list[str] = []
        counts = self.get_action_counts(account_id, days=30)
        last_dates = self.get_last_analysis_dates(account_id)
        suggestions = self.get_suggestions(account_id)

        # --- Historia ---
        if counts:
            lines.append("## Historia konta (ostatnie 30 dni)")
            parts = []
            for atype, cnt in sorted(counts.items(), key=lambda x: -x[1]):
                parts.append(f"{cnt}x {atype}")
            lines.append("- " + ", ".join(parts))

            for atype in ANALYSIS_TYPES:
                if atype in last_dates:
                    lines.append(f"- Ostatnia {atype}: {last_dates[atype]}")
                elif atype in AVAILABLE_ANALYSES:
                    lines.append(f"- {AVAILABLE_ANALYSES[atype]}: nigdy")
            lines.append("")

        # --- Sugestie ---
        if suggestions:
            lines.append("## Sugestie")
            priority_icons = {"high": "🔴", "medium": "🟡", "low": "🟢"}
            for s in suggestions[:5]:
                icon = priority_icons.get(s["priority"], "⚪")
                lines.append(f"- {icon} {s['title']}")
            lines.append("")

        if not lines:
            return "Brak historii — to pierwsze użycie na tym koncie."

        return "\n".join(lines)
