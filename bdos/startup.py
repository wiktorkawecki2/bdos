"""Startup banner — wyświetlany przy starcie sesji Claude Code."""
try:
    import bdos  # noqa: F401 — guard: cicho wyjdź gdy pakiet nie zainstalowany
except ImportError:
    raise SystemExit(0)

import sys
from pathlib import Path


def banner() -> str:
    """Zwraca status systemu przy starcie."""
    parts = []

    # Nagłówek
    try:
        from bdos import __version__
        parts.append(f"BDOS AI v{__version__} by Krzysztof & Karol")
    except Exception:
        parts.append("BDOS AI by Krzysztof & Karol")

    # Wersja API + Python
    info = []
    try:
        from bdos.engine.query_engine import SCHEMA_API_VERSION
        info.append(f"Google Ads API {SCHEMA_API_VERSION}")
    except Exception:
        pass
    info.append(f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} | {sys.executable}")

    parts.append(" | ".join(info))

    # Konta + credentials (BEZ czytania zawartości pliku)
    status = []
    try:
        from bdos.core.registry import Registry
        reg = Registry()
        accs = reg.all()
        status.append(f"Kont: {len(accs)}")
    except Exception:
        status.append("Kont: 0")

    cred_path = Path.home() / ".bdos" / "credentials.yaml"
    if cred_path.exists():
        status.append("Credentials: OK")
    else:
        status.append("Credentials: brak — uruchom bdos config")

    parts.append(" | ".join(status))

    # Własne repo
    try:
        from bdos.updater import is_fork_mode, get_overwritten_changes
        if is_fork_mode():
            parts.append("Repo: własne")
            overwritten = get_overwritten_changes()
            if overwritten:
                parts.append(
                    f"Ostatni update nadpisał {len(overwritten)} Twoich plików "
                    f"— zapytaj co się zmieniło"
                )
    except Exception:
        pass

    # Pending intenty
    # W fork mode: tylko intenty z fork_update (source=fork_update)
    # Poza fork mode: wszystkie intenty
    try:
        from bdos.updater import get_pending_intents, is_fork_mode
        pending = get_pending_intents()
        if pending:
            if is_fork_mode():
                # W fork mode pokaż tylko intenty stworzone przez fork_update
                fork_intents = [p for p in pending if p.get("source") == "fork_update"]
                if fork_intents:
                    parts.append(f"Intenty: {len(fork_intents)} do ponownego wdrożenia (nadpisane przez update)")
            else:
                parts.append(f"Intenty: {len(pending)} do ponownego wdrożenia")
    except Exception:
        pass

    # Cache vacuum — czyść orfany starsze niż 7 dni
    try:
        from bdos.core.store import Store
        Store().cache_vacuum()
    except Exception:
        pass

    # Zadania na dziś
    try:
        from bdos.tools.todos import get_overdue, get_due_today
        overdue = get_overdue()
        due_today = get_due_today()
        total = len(overdue) + len(due_today)
        if total > 0:
            msg = f"Zadania: {total} na dziś"
            if overdue:
                msg += f" (w tym {len(overdue)} zaległych!)"
            parts.append(msg)
    except Exception:
        pass

    return "\n".join(parts)


if __name__ == "__main__":
    import platform
    if platform.system() == "Windows":
        sys.stdout.reconfigure(encoding="utf-8")
    print(banner())
