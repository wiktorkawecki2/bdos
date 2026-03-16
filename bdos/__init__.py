"""BDOS — Google Ads Management System."""
__version__ = "1.0.2"

import io
import sys

# --- Sprawdzenie wersji Pythona (PRZED importami z nową składnią) ---
if sys.version_info < (3, 12):
    raise SystemExit(
        "\n  BDOS wymaga Python 3.12 lub nowszego.\n"
        "  Masz: Python {}.{}\n\n"
        "  Pobierz najnowszego Pythona: https://www.python.org/downloads/\n"
        "  Po instalacji uruchom ponownie terminal.\n".format(*sys.version_info[:2])
    )

from dataclasses import dataclass

from bdos.core.registry import Account, Registry
from bdos.core.client import AdsClient
from bdos.core.store import Store
from bdos.engine.query_engine import QueryEngine


@dataclass
class BdosContext:
    """Wszystko czego potrzebujesz do pracy z kontem — w jednym obiekcie."""
    account: Account
    client: AdsClient
    engine: QueryEngine
    store: Store
    reg: Registry
    customer_id: str  # acc.id bez myślników (do mutacji)

    @property
    def context(self) -> str:
        """Podsumowanie konfiguracji konta — cel, targety, preferencje, todos, sezonowość."""
        import datetime

        a = self.account
        p = a.profile
        parts: list[str] = []

        if p.goal:
            parts.append(f"cel: {p.goal}")
        if p.target_roas is not None:
            parts.append(f"target ROAS: {int(p.target_roas)}%")
        if p.target_cpa is not None:
            parts.append(f"target CPA: {p.target_cpa} {a.currency}")
        if p.competitors:
            parts.append(f"konkurencja: {', '.join(p.competitors)}")

        # Zbierz linie dodatkowe (PRZED sezonowością, bo insights mogą dodawać extra_lines)
        extra_lines: list[str] = []

        # Sezonowość — ludzki język, bez surowych indeksów
        if p.seasonality:
            try:
                from bdos.core.onboarding import get_seasonality_insights, MONTH_NAMES_PL
                ly_monthly = p.last_year_monthly if hasattr(p, 'last_year_monthly') else {}
                insights = get_seasonality_insights(
                    p.seasonality,
                    last_year_monthly={str(k): v for k, v in ly_monthly.items()} if ly_monthly else None,
                )
                if insights:
                    # Znajdź ranking (zawiera "był" + "z 12" / "z X") — to główny kontekst
                    ranking = next((i for i in insights if "był" in i.message and ". z " in i.message), None)
                    main = ranking or insights[0]
                    parts.append(f"sezon: {main.message}")
                    # Najważniejszy action (high/medium severity) jako dodatkowa linia
                    for ins in insights:
                        if ins is not main and ins.action and ins.severity in ("high", "medium"):
                            extra_lines.append(f"  📅 {ins.message} {ins.action}")
                            break
            except Exception:
                # Fallback na prosty label gdy get_seasonality_insights niedostępne
                today = datetime.date.today()
                cur_m = str(today.month)
                cur_idx = p.seasonality.get(cur_m)
                if cur_idx is not None:
                    label = "szczyt" if cur_idx > 120 else "dołek" if cur_idx < 80 else "norma"
                    parts.append(f"sezon: {label}")

        if a.rules:
            parts.append(f"reguły: {len(a.rules)}")
        if a.safety.require_confirm_above != 500.0 or a.safety.min_budget != 0.0:
            parts.append(f"safety: max {a.safety.require_confirm_above} {a.currency}/dzień")

        notes = p.notes.strip() if p.notes else ""
        if notes:
            # Ukryj surowe indeksy sezonowości gdy mamy get_seasonality_insights
            if p.seasonality and ("indeks" in notes.lower() or "SZCZYT" in notes or "DOŁEK" in notes):
                pass  # Sezonowość prezentowana przez insights, nie surowe indeksy
            else:
                extra_lines.append(f"  📝 {notes}")

        if p.preferences:
            extra_lines.append(f"  ⚠ Preferencje: {' | '.join(p.preferences)}")

        # Todos — z pliku YAML, bez API
        try:
            from bdos.tools.todos import get_tasks, get_overdue
            tasks = get_tasks(a.alias)
            if tasks:
                overdue = [t for t in get_overdue() if t.get("account") == a.alias]
                todo_str = f"  📋 Todo: {len(tasks)} zadań"
                if overdue:
                    todo_str += f" ({len(overdue)} zaległych!)"
                extra_lines.append(todo_str)
        except Exception:
            pass  # todos niedostępne — nie blokuj connect()

        if not parts and not extra_lines:
            return ""

        header = f"{a.name} | {' | '.join(parts)}" if parts else a.name
        if extra_lines:
            header += "\n" + "\n".join(extra_lines)
        return header


def connect(alias: str) -> BdosContext:
    """Jeden import, zero boilerplate'u.

    Użycie:
        from bdos import connect
        ctx = connect("alias-konta")
        rows = ctx.client.query(gaql)
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, io.UnsupportedOperation):
        pass  # stdout jest pipe/przekierowany

    reg = Registry()
    acc = reg.get(alias)
    store = Store()
    client = AdsClient(account=acc, credentials=reg.credentials, store=store)
    engine = QueryEngine(client=client, store=store)
    customer_id = acc.id.replace("-", "")

    return BdosContext(
        account=acc, client=client, engine=engine,
        store=store, reg=reg, customer_id=customer_id,
    )
