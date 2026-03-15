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

        # Sezonowość z kierunkiem (bieżący → następny miesiąc)
        if p.seasonality:
            today = datetime.date.today()
            cur_m = str(today.month)
            next_m = str(today.month % 12 + 1)
            cur_idx = p.seasonality.get(cur_m)
            next_idx = p.seasonality.get(next_m)
            if cur_idx is not None:
                label = "szczyt" if cur_idx > 120 else "dołek" if cur_idx < 80 else "norma"
                season_str = f"sezon: {label} ({int(cur_idx)}%)"
                if next_idx is not None and next_idx != cur_idx:
                    arrow = "↗" if next_idx > cur_idx else "↘"
                    next_label = "szczyt" if next_idx > 120 else "dołek" if next_idx < 80 else "norma"
                    season_str += f" → {next_label} ({int(next_idx)}%) {arrow}"
                parts.append(season_str)

        if a.rules:
            parts.append(f"reguły: {len(a.rules)}")
        if a.safety.require_confirm_above != 500.0 or a.safety.min_budget != 0.0:
            parts.append(f"safety: max {a.safety.require_confirm_above} {a.currency}/dzień")

        # Zbierz linie dodatkowe
        extra_lines: list[str] = []

        notes = p.notes.strip() if p.notes else ""
        if notes:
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
