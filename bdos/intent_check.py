"""Hook PostToolUse — rejestruje edycje plików bdos/ w my/.intent_pending.

Stdout z PostToolUse NIE dociera do kontekstu Claude.
Ten hook:
1. Zapisuje ścieżkę do my/.intent_pending (dla UserPromptSubmit hooka)
2. Drukuje powiadomienie w terminalu dla użytkownika
"""
try:
    import bdos  # noqa: F401 — guard: cicho wyjdź gdy pakiet nie zainstalowany
except ImportError:
    raise SystemExit(0)

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PENDING_FILE = PROJECT_ROOT / "my" / ".intent_pending"


def _add_pending(file_path: str) -> None:
    """Dopisz plik do .intent_pending (unikalne wpisy)."""
    PENDING_FILE.parent.mkdir(parents=True, exist_ok=True)
    existing = set()
    if PENDING_FILE.exists():
        existing = set(PENDING_FILE.read_text(encoding="utf-8").strip().splitlines())
    if file_path not in existing:
        existing.add(file_path)
        PENDING_FILE.write_text("\n".join(sorted(existing)) + "\n", encoding="utf-8")


def _to_relative(file_path: str) -> str:
    """Konwertuj absolutną ścieżkę do relatywnej od project root."""
    normalized = file_path.replace("\\", "/")
    root_str = str(PROJECT_ROOT).replace("\\", "/")
    if normalized.startswith(root_str):
        normalized = normalized[len(root_str):].lstrip("/")
    return normalized


def main() -> None:
    import platform
    if platform.system() == "Windows":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        data = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, ValueError):
        return

    file_path = data.get("tool_input", {}).get("file_path", "")
    relative = _to_relative(file_path)
    normalized = file_path.replace("\\", "/")

    # Sprawdź czy plik jest w bdos/ (relatywna lub absolutna ścieżka)
    is_bdos = relative.startswith("bdos/") or "/bdos/" in normalized
    if is_bdos:
        # Fork mode — git śledzi zmiany, intenty niepotrzebne
        try:
            from bdos.updater import is_fork_mode
            if is_fork_mode():
                return
        except Exception:
            pass
        if "intent_check.py" in relative or "intent_remind.py" in relative:
            return
        # Użyj relatywnej ścieżki jeśli zaczyna się od bdos/, inaczej wyciągnij z absolutnej
        pending_path = relative if relative.startswith("bdos/") else normalized.split("/bdos/", 1)[-1]
        if not pending_path.startswith("bdos/"):
            pending_path = "bdos/" + pending_path
        _add_pending(pending_path)
        print("[BDOS] Plik core zmieniony — sprawdz czy Claude zapisal intent.")


if __name__ == "__main__":
    main()
