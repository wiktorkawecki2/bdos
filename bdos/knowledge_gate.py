"""Hook PreToolUse — blokuje skrypty API dopóki Claude nie przeczyta knowledge-scripts.md.

Mechanizm:
1. SessionStart kasuje flagę (nowa sesja = czysta karta)
2. Gdy Bash zawiera pattern API (connect(, engine.execute, client.query) → sprawdza flagę
3. Brak flagi → exit 2 (BLOKADA) z komunikatem
4. Hook PostToolUse na Read ustawia flagę gdy plik to knowledge-scripts.md
"""

import json
import sys
import tempfile
from pathlib import Path

FLAG_FILE = Path(tempfile.gettempdir()) / ".bdos_knowledge_read"

API_PATTERNS = [
    "connect(",
    "engine.execute",
    "client.query",
    "client.mutate",
    "ctx.engine",
    "ctx.client",
]


def clear_flag() -> None:
    """Kasuj flagę — wywoływane przy starcie sesji."""
    if FLAG_FILE.exists():
        FLAG_FILE.unlink()


def set_flag() -> None:
    """Ustaw flagę — wywoływane po przeczytaniu knowledge-scripts.md."""
    FLAG_FILE.write_text("read", encoding="utf-8")


def is_flagged() -> bool:
    """Czy knowledge-scripts.md został przeczytany w tej sesji?"""
    return FLAG_FILE.exists()


def check_bash() -> None:
    """PreToolUse hook na Bash — blokuj jeśli API bez flagi."""
    try:
        data = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, ValueError):
        return

    command = data.get("tool_input", {}).get("command", "")

    # Czy komenda zawiera pattern API?
    has_api = any(p in command for p in API_PATTERNS)
    if not has_api:
        return

    if is_flagged():
        return

    # BLOKADA — exit 2
    print(
        "STOP: Przed uruchomieniem skryptu API musisz przeczytać knowledge-scripts.md.\n"
        "Użyj Read tool: bdos/data/knowledge-scripts.md\n"
        "Dopiero potem uruchom skrypt."
    )
    sys.exit(2)


def check_read() -> None:
    """PostToolUse hook na Read — ustaw flagę jeśli przeczytano knowledge-scripts.md."""
    try:
        data = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, ValueError):
        return

    file_path = data.get("tool_input", {}).get("file_path", "")
    normalized = file_path.replace("\\", "/")

    if "knowledge-scripts.md" in normalized:
        set_flag()


if __name__ == "__main__":
    # Wywoływany z argumentem: bash_check | read_check | clear
    import platform
    if platform.system() == "Windows":
        sys.stdout.reconfigure(encoding="utf-8")

    action = sys.argv[1] if len(sys.argv) > 1 else ""

    if action == "bash_check":
        check_bash()
    elif action == "read_check":
        check_read()
    elif action == "clear":
        clear_flag()
    else:
        print(f"Usage: knowledge_gate.py [bash_check|read_check|clear]")
        sys.exit(1)
