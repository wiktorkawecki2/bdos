"""AccountLearner — system uczenia się z historii użytkowania konta."""

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta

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

# Minimalny czas (dni) na ocenę skuteczności akcji
EFFECTIVENESS_WAIT_DAYS = 7

# Sesja = akcje w odstępie < SESSION_GAP_MINUTES minut
SESSION_GAP_MINUTES = 30

# Min. powtórzeń sekwencji, żeby uznać za wzorzec
MIN_PATTERN_REPEATS = 3


class AccountLearner:
    """Uczy się z historii użytkowania konta — wzorce, progi, luki, sugestie."""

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
    #  Insighty — budowanie
    # ------------------------------------------------------------------ #

    def get_insights(self, account_id: str) -> list[dict]:
        """Pobierz zapisane insighty dla konta."""
        return self.store.insight_list(account_id)

    def build_insights(self, account_id: str) -> None:
        """Zbuduj insighty na podstawie historii akcji."""
        # Cleanup starych danych (> 6 miesięcy)
        self.store.action_cleanup(months=6)

        actions = self.store.action_list(account_id, days=180, limit=500)
        if not actions:
            return

        self._analyze_gaps(account_id, actions)
        self._analyze_action_patterns(account_id, actions)
        self._analyze_thresholds(account_id, actions)
        self._analyze_effectiveness(account_id, actions)

    def _analyze_gaps(self, account_id: str, actions: list[dict]) -> None:
        """Wykryj typy analiz nigdy/dawno nie robione."""
        done_types = {a["action_type"] for a in actions}
        last_dates = self.get_last_analysis_dates(account_id)

        for atype, label in AVAILABLE_ANALYSES.items():
            if atype not in done_types:
                self.store.insight_upsert(
                    account_id, "gap", f"gap_{atype}",
                    f"{label} — nigdy nie sprawdzane",
                    f"Analiza '{label}' nigdy nie została wykonana na tym koncie. "
                    f"Może ujawnić nowe możliwości optymalizacji.",
                    confidence=0.9,
                )
            elif atype in last_dates:
                last = datetime.fromisoformat(last_dates[atype])
                days_ago = (datetime.now() - last).days
                if days_ago > PERIODIC_REVIEW_DAYS:
                    self.store.insight_upsert(
                        account_id, "gap", f"gap_{atype}",
                        f"{label} — ostatnio {days_ago} dni temu",
                        f"Analiza '{label}' nie była robiona od {days_ago} dni. "
                        f"Warto sprawdzić czy nic się nie zmieniło.",
                        confidence=0.7,
                    )

    def _analyze_action_patterns(self, account_id: str, actions: list[dict]) -> None:
        """Znajdź powtarzające się sekwencje akcji."""
        # Podziel na sesje (akcje w odstępie < 30 min)
        sessions = self._split_sessions(actions)
        if len(sessions) < MIN_PATTERN_REPEATS:
            return

        # Wyciągnij sekwencje action_type per sesja
        sequences = []
        for session in sessions:
            seq = tuple(a["action_type"] for a in session)
            if len(seq) >= 2:
                sequences.append(seq)

        # Policz pary i trójki (podsekwencje)
        pair_counter: Counter = Counter()
        triple_counter: Counter = Counter()
        for seq in sequences:
            seen_pairs = set()
            seen_triples = set()
            for i in range(len(seq) - 1):
                pair = (seq[i], seq[i + 1])
                if pair not in seen_pairs:
                    pair_counter[pair] += 1
                    seen_pairs.add(pair)
            for i in range(len(seq) - 2):
                triple = (seq[i], seq[i + 1], seq[i + 2])
                if triple not in seen_triples:
                    triple_counter[triple] += 1
                    seen_triples.add(triple)

        # Trójki ważniejsze od par
        for triple, count in triple_counter.most_common(3):
            if count >= MIN_PATTERN_REPEATS:
                key = f"pattern_{'_'.join(triple)}"
                self.store.insight_upsert(
                    account_id, "pattern", key,
                    f"Powtarzalny wzorzec: {' → '.join(triple)}",
                    f"Sekwencja {' → '.join(triple)} powtórzona {count}x. "
                    f"To Twój typowy proces optymalizacji.",
                    evidence={"sequence": list(triple), "count": count},
                    confidence=min(0.5 + count * 0.1, 0.95),
                )

        for pair, count in pair_counter.most_common(5):
            if count >= MIN_PATTERN_REPEATS:
                key = f"pattern_{'_'.join(pair)}"
                # Nie nadpisuj jeśli mamy trójkę z tą parą
                existing = self.store.insight_list(account_id, "pattern")
                already_covered = any(
                    pair[0] in (i.get("evidence") or {}).get("sequence", [])
                    and pair[1] in (i.get("evidence") or {}).get("sequence", [])
                    for i in existing
                )
                if not already_covered:
                    self.store.insight_upsert(
                        account_id, "pattern", key,
                        f"Powtarzalny wzorzec: {' → '.join(pair)}",
                        f"Sekwencja {' → '.join(pair)} powtórzona {count}x.",
                        evidence={"sequence": list(pair), "count": count},
                        confidence=min(0.4 + count * 0.1, 0.9),
                    )

    def _analyze_thresholds(self, account_id: str, actions: list[dict]) -> None:
        """Ucz się progów reakcji — na jakie wartości user reaguje."""
        # Zbierz akcje optymalizacyjne z metrykami
        optimize_actions = [
            a for a in actions
            if a["action_type"].startswith("optimize_") and a.get("metrics_snapshot")
        ]
        if not optimize_actions:
            return

        # Grupuj metryki per typ optymalizacji
        metrics_by_type: dict[str, list[dict]] = defaultdict(list)
        for a in optimize_actions:
            m = a["metrics_snapshot"]
            if isinstance(m, str):
                m = json.loads(m)
            metrics_by_type[a["action_type"]].append(m)

        # Dla każdej metryki sprawdź na jakie wartości user reaguje
        for action_type, metrics_list in metrics_by_type.items():
            if len(metrics_list) < 2:
                continue

            for metric_name in ("cpa", "cost", "roas"):
                values = [m[metric_name] for m in metrics_list if metric_name in m]
                if len(values) < 2:
                    continue

                avg_val = sum(values) / len(values)
                min_val = min(values)
                key = f"threshold_{action_type}_{metric_name}"

                if metric_name == "roas":
                    self.store.insight_upsert(
                        account_id, "threshold", key,
                        f"Próg reakcji: {metric_name.upper()} ≤ {avg_val:.0f}%",
                        f"Optymalizujesz ({action_type}) gdy {metric_name.upper()} "
                        f"spada do ~{avg_val:.0f}% (zakres: {min_val:.0f}%-{max(values):.0f}%).",
                        evidence={"values": values, "avg": avg_val},
                        confidence=min(0.4 + len(values) * 0.1, 0.9),
                    )
                else:
                    self.store.insight_upsert(
                        account_id, "threshold", key,
                        f"Próg reakcji: {metric_name.upper()} ≥ {avg_val:.0f}",
                        f"Optymalizujesz ({action_type}) gdy {metric_name.upper()} "
                        f"osiąga ~{avg_val:.0f} (zakres: {min_val:.0f}-{max(values):.0f}).",
                        evidence={"values": values, "avg": avg_val},
                        confidence=min(0.4 + len(values) * 0.1, 0.9),
                    )

    def _analyze_effectiveness(self, account_id: str, actions: list[dict]) -> None:
        """Porównaj metryki przed/po akcji (ze snapshotów)."""
        optimize_actions = [
            a for a in actions
            if a["action_type"].startswith("optimize_")
            and a.get("metrics_snapshot")
            and a.get("entity_name")
        ]

        for action in optimize_actions:
            created = datetime.fromisoformat(action["created_at"])
            if (datetime.now() - created).days < EFFECTIVENESS_WAIT_DAYS:
                continue  # za wcześnie na ocenę

            before_metrics = action["metrics_snapshot"]
            if isinstance(before_metrics, str):
                before_metrics = json.loads(before_metrics)

            # Szukaj snapshotów po akcji
            entity_type = action.get("entity_type", "campaigns")
            snapshots = self.store.snapshot_list(
                action["account_id"], entity_type, action["entity_name"]
            )
            if not snapshots:
                continue

            # Znajdź snapshot po akcji (najnowszy po dacie akcji)
            after_snapshot = None
            for s in snapshots:
                if s["period"] > action["created_at"][:10]:
                    after_snapshot = s["metrics"]
                    break

            if not after_snapshot:
                continue

            # Porównaj CPA
            if "cpa" in before_metrics and "cpa" in after_snapshot:
                before_cpa = before_metrics["cpa"]
                after_cpa = after_snapshot["cpa"]
                if before_cpa > 0:
                    change_pct = ((after_cpa - before_cpa) / before_cpa) * 100
                    key = f"effective_{action['action_type']}_{action['entity_name']}"
                    if change_pct < -5:
                        self.store.insight_upsert(
                            action["account_id"], "effective_action", key,
                            f"{action['action_type']} obniżył CPA o {abs(change_pct):.0f}%",
                            f"Po {action['action_type']} na '{action['entity_name']}' "
                            f"CPA spadło z {before_cpa:.0f} do {after_cpa:.0f} "
                            f"({change_pct:+.0f}%).",
                            evidence={
                                "before_cpa": before_cpa, "after_cpa": after_cpa,
                                "change_pct": change_pct,
                            },
                            confidence=0.7,
                        )

    def _split_sessions(self, actions: list[dict]) -> list[list[dict]]:
        """Podziel akcje na sesje (przerwa > 30 min = nowa sesja)."""
        if not actions:
            return []

        # Akcje są DESC — odwróć do chronologicznej kolejności
        sorted_actions = list(reversed(actions))
        sessions: list[list[dict]] = [[sorted_actions[0]]]

        for action in sorted_actions[1:]:
            prev_time = datetime.fromisoformat(sessions[-1][-1]["created_at"])
            curr_time = datetime.fromisoformat(action["created_at"])
            gap = (curr_time - prev_time).total_seconds() / 60

            if gap > SESSION_GAP_MINUTES:
                sessions.append([action])
            else:
                sessions[-1].append(action)

        return sessions

    # ------------------------------------------------------------------ #
    #  Sugestie
    # ------------------------------------------------------------------ #

    def get_suggestions(self, account_id: str) -> list[dict]:
        """Generuj proaktywne sugestie na podstawie historii i insightów."""
        suggestions: list[dict] = []
        last_dates = self.get_last_analysis_dates(account_id)
        counts = self.get_action_counts(account_id, days=30)
        now = datetime.now()

        # 1. Periodic review — analizy dawno nie robione
        for atype, label in AVAILABLE_ANALYSES.items():
            if atype in last_dates:
                last = datetime.fromisoformat(last_dates[atype])
                days_ago = (now - last).days
                if days_ago > PERIODIC_REVIEW_DAYS:
                    suggestions.append({
                        "priority": "medium",
                        "title": f"{label} — nie sprawdzane od {days_ago} dni",
                        "description": f"Ostatnia analiza: {last_dates[atype]}. "
                                       f"Warto odświeżyć.",
                        "based_on": f"Ostatnia analiza {days_ago} dni temu",
                        "suggestion_type": "periodic_review",
                    })

        # 2. New capability — analizy nigdy nie robione
        done_types = set(counts.keys()) | set(last_dates.keys())
        for atype, label in AVAILABLE_ANALYSES.items():
            if atype not in done_types:
                suggestions.append({
                    "priority": "low",
                    "title": f"{label} — jeszcze nie próbowane",
                    "description": f"Analiza '{label}' nigdy nie była wykonana. "
                                   f"Może ujawnić nowe możliwości.",
                    "based_on": "Brak historii tego typu analizy",
                    "suggestion_type": "new_capability",
                })

        # 3. Follow-up — akcje optymalizacyjne z ostatnich dni
        recent_optimizations = self.store.action_list(
            account_id, days=EFFECTIVENESS_WAIT_DAYS + 3, limit=20
        )
        for action in recent_optimizations:
            if not action["action_type"].startswith("optimize_"):
                continue
            created = datetime.fromisoformat(action["created_at"])
            days_since = (now - created).days
            if 3 <= days_since <= EFFECTIVENESS_WAIT_DAYS + 3:
                entity = action.get("entity_name") or action.get("entity_type") or ""
                suggestions.append({
                    "priority": "high",
                    "title": f"Sprawdź efekt: {action['action_type']} ({entity})",
                    "description": f"{days_since} dni temu wykonano "
                                   f"{action['action_type']}"
                                   f"{f' na {entity}' if entity else ''}. "
                                   f"Czas sprawdzić czy przyniosło efekt.",
                    "based_on": f"Akcja z {action['created_at'][:10]}",
                    "suggestion_type": "follow_up",
                })

        # Sortuj: high → medium → low
        priority_order = {"high": 0, "medium": 1, "low": 2}
        suggestions.sort(key=lambda s: priority_order.get(s["priority"], 9))

        return suggestions

    # ------------------------------------------------------------------ #
    #  Kontekst dla Claude
    # ------------------------------------------------------------------ #

    def get_account_context(self, account_id: str) -> str:
        """Sformatowany kontekst konta — historia, wzorce, sugestie."""
        lines: list[str] = []
        counts = self.get_action_counts(account_id, days=30)
        last_dates = self.get_last_analysis_dates(account_id)
        insights = self.get_insights(account_id)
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

        # --- Wzorce i insighty ---
        patterns = [i for i in insights if i["category"] in ("pattern", "effective_action", "threshold")]
        if patterns:
            lines.append("## Nauczone wzorce")
            for p in patterns[:4]:
                lines.append(f"- {p['detail']}")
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
            return "Brak historii — to pierwsze użycie Account Learnera na tym koncie."

        return "\n".join(lines)
