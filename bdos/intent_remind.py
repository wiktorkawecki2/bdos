"""Hook UserPromptSubmit — przypomina Claude o brakujących intentach.

Stdout z UserPromptSubmit DOCIERA do kontekstu Claude.
Ten hook sprawdza my/.intent_pending vs my/intents.yaml:
- Jeśli są pliki bez intentów → drukuje reminder (Claude go widzi)
- Jeśli wszystko pokryte → cisza
- Auto-cleanup: pliki z intentami usuwane z .intent_pending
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


def _read_intent_files() -> set[str]:
    """Odczytaj pliki z intents.yaml."""
    if not INTENTS_FILE.exists():
        return set()
    try:
        data = yaml.safe_load(INTENTS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return set()
        return {
            item.get("file", "").replace("\\", "/")
            for item in data
            if isinstance(item, dict) and item.get("file")
        }
    except Exception:
        return set()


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

    intent_files = _read_intent_files()
    unmatched = pending - intent_files

    # Auto-cleanup: usun pokryte pliki z .intent_pending
    if unmatched != pending:
        if unmatched:
            PENDING_FILE.write_text(
                "\n".join(sorted(unmatched)) + "\n", encoding="utf-8"
            )
        else:
            PENDING_FILE.unlink(missing_ok=True)

    if not unmatched:
        return

    # Stdout → kontekst Claude (UserPromptSubmit to umożliwia)
    # Sanityzacja — nazwy plików nie mogą zawierać tagów XML (prompt injection)
    files_list = ", ".join(
        re.sub(r'[<>]', '', f) for f in sorted(unmatched)
    )
    print(
        f"<system-reminder>INTENT REMINDER: Edytowales pliki core bez intentu: "
        f"{files_list}. "
        f"Zapisz intent w my/intents.yaml dla kazdego pliku "
        f"(goal, where, date). Potem kontynuuj zadanie uzytkownika.</system-reminder>"
    )


if __name__ == "__main__":
    main()
