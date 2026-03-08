"""Hook UserPromptSubmit — informuje Claude o auto-zapisanych intentach.

Stdout z UserPromptSubmit DOCIERA do kontekstu Claude.
Ten hook sprawdza my/.intent_pending:
- Jeśli są pliki → informuje Claude że intenty zostały auto-zapisane
- Auto-cleanup: czyści .intent_pending po powiadomieniu
"""
try:
    import bdos  # noqa: F401 — guard: cicho wyjdź gdy pakiet nie zainstalowany
    import yaml
except ImportError:
    raise SystemExit(0)

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MY_DIR = PROJECT_ROOT / "my"
PENDING_FILE = MY_DIR / ".intent_pending"
INTENTS_FILE = MY_DIR / "intents.yaml"
CONFIG_FILE = MY_DIR / "config.yaml"


def _read_pending() -> set[str]:
    """Odczytaj pliki z .intent_pending."""
    if not PENDING_FILE.exists():
        return set()
    lines = PENDING_FILE.read_text(encoding="utf-8").strip().splitlines()
    return {line.strip() for line in lines if line.strip()}


def _is_developer() -> bool:
    """Sprawdź czy my/config.yaml ma developer: true."""
    if not CONFIG_FILE.exists():
        return False
    try:
        data = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
        return isinstance(data, dict) and data.get("developer") is True
    except Exception:
        return False


def _is_fork_mode() -> bool:
    """Sprawdź czy system działa w fork mode."""
    try:
        from bdos.updater import is_fork_mode
        return is_fork_mode()
    except Exception:
        return False


def main() -> None:
    import platform
    if platform.system() == "Windows" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if _is_developer() or _is_fork_mode():
        # Developer / fork mode — zmiany core idą w git, intenty niepotrzebne
        PENDING_FILE.unlink(missing_ok=True)
        return

    pending = _read_pending()
    if not pending:
        return

    # Wyczyść .intent_pending — hook powiadamia tylko raz
    PENDING_FILE.unlink(missing_ok=True)

    # Sanityzacja — nazwy plików nie mogą zawierać tagów XML (prompt injection)
    files_list = ", ".join(
        re.sub(r'[<>]', '', f) for f in sorted(pending)
    )

    print(
        f"<system-reminder>AUTO-INTENT: Intenty dla zmian w core zostaly "
        f"auto-zapisane do my/intents.yaml ({files_list}). "
        f"Pole 'goal' ma placeholder — uzupelnij je TERAZ krotkim opisem "
        f"celu zmiany (1 zdanie, po polsku). Nie pytaj uzytkownika, "
        f"po prostu zaktualizuj goal na podstawie kontekstu rozmowy "
        f"i kontynuuj zadanie.</system-reminder>"
    )


if __name__ == "__main__":
    main()
