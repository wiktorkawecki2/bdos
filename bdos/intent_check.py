"""Hook PostToolUse — auto-zapisuje intenty przy edycji plików bdos/.

Stdout z PostToolUse NIE dociera do kontekstu Claude.
Ten hook:
1. Wykrywa edycje plików w bdos/ (core)
2. Automatycznie zapisuje intent do my/intents.yaml z kodem ze zmiany
3. Zapisuje ścieżkę do my/.intent_pending (dla UserPromptSubmit hooka — info dla Claude)
"""
try:
    import bdos  # noqa: F401 — guard: cicho wyjdź gdy pakiet nie zainstalowany
except ImportError:
    raise SystemExit(0)

import json
import sys
from datetime import date
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MY_DIR = PROJECT_ROOT / "my"
PENDING_FILE = MY_DIR / ".intent_pending"
INTENTS_FILE = MY_DIR / "intents.yaml"


def _to_relative(file_path: str) -> str:
    """Konwertuj absolutną ścieżkę do relatywnej od project root."""
    normalized = file_path.replace("\\", "/")
    root_str = str(PROJECT_ROOT).replace("\\", "/")
    if normalized.startswith(root_str):
        normalized = normalized[len(root_str):].lstrip("/")
    return normalized


def _normalize_bdos_path(relative: str, normalized: str) -> str:
    """Wyciągnij ścieżkę bdos/ z relatywnej lub absolutnej."""
    if relative.startswith("bdos/"):
        return relative
    part = normalized.split("/bdos/", 1)[-1]
    if not part.startswith("bdos/"):
        return "bdos/" + part
    return part


def _read_intents() -> list:
    """Odczytaj istniejące intenty z my/intents.yaml."""
    if not INTENTS_FILE.exists():
        return []
    try:
        data = yaml.safe_load(INTENTS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def _save_intents(intents: list) -> None:
    """Zapisz intenty do my/intents.yaml."""
    MY_DIR.mkdir(parents=True, exist_ok=True)
    with open(INTENTS_FILE, "w", encoding="utf-8") as f:
        yaml.dump(intents, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def _add_pending(file_path: str) -> None:
    """Dopisz plik do .intent_pending (unikalne wpisy)."""
    PENDING_FILE.parent.mkdir(parents=True, exist_ok=True)
    existing = set()
    if PENDING_FILE.exists():
        existing = set(PENDING_FILE.read_text(encoding="utf-8").strip().splitlines())
    if file_path not in existing:
        existing.add(file_path)
        PENDING_FILE.write_text("\n".join(sorted(existing)) + "\n", encoding="utf-8")


def _extract_code_snippet(tool_input: dict, tool_name: str) -> str:
    """Wyciągnij snippet kodu ze zmiany."""
    if tool_name == "Edit":
        new = tool_input.get("new_string", "")
        if new:
            return new
    elif tool_name == "Write":
        content = tool_input.get("content", "")
        if content:
            # Przy Write cały plik — ogranicz do 80 linii
            lines = content.splitlines()
            if len(lines) > 80:
                return "\n".join(lines[:80]) + f"\n# ... (+{len(lines) - 80} lines)"
            return content
    return "(kod niedostępny)"


def _extract_where(tool_input: dict, tool_name: str) -> str:
    """Spróbuj wyciągnąć kontekst 'where' z old_string."""
    if tool_name == "Edit":
        old = tool_input.get("old_string", "")
        if old:
            # Szukaj def/class w old_string
            for line in old.splitlines():
                stripped = line.strip()
                if stripped.startswith("def ") or stripped.startswith("class "):
                    return stripped.split("(")[0].split(":")[0]
            # Fallback: pierwsze 60 znaków
            first_line = old.strip().splitlines()[0] if old.strip() else ""
            return first_line[:60]
    return "(auto-detected)"


def _auto_save_intent(bdos_path: str, tool_input: dict, tool_name: str) -> bool:
    """Automatycznie zapisz intent do my/intents.yaml. Zwraca True jeśli zapisano."""
    intents = _read_intents()

    code = _extract_code_snippet(tool_input, tool_name)
    where = _extract_where(tool_input, tool_name)
    today = date.today().isoformat()

    # Sprawdź czy intent dla tego pliku już istnieje — zaktualizuj
    for intent in intents:
        if isinstance(intent, dict) and intent.get("file") == bdos_path:
            intent["code"] = code
            intent["where"] = where
            intent["date"] = today
            intent["auto"] = True
            _save_intents(intents)
            return True

    # Nowy intent
    intents.append({
        "file": bdos_path,
        "goal": "(auto) zmiana w core — uzupełnij cel przy następnym wdrożeniu",
        "where": where,
        "code": code,
        "date": today,
        "auto": True,
    })
    _save_intents(intents)
    return True


def main() -> None:
    import platform
    if platform.system() == "Windows" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        data = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, ValueError):
        return

    tool_name = data.get("tool_name", "")
    tool_input = data.get("tool_input", {})
    file_path = tool_input.get("file_path", "")
    relative = _to_relative(file_path)
    normalized = file_path.replace("\\", "/")

    # Sprawdź czy plik jest w bdos/ (relatywna lub absolutna ścieżka)
    is_bdos = relative.startswith("bdos/") or "/bdos/" in normalized
    if not is_bdos:
        return

    # Fork mode — git śledzi zmiany, intenty niepotrzebne
    try:
        from bdos.updater import is_fork_mode
        if is_fork_mode():
            return
    except Exception:
        pass

    # Developer mode — zmiany core idą w git
    try:
        config_file = MY_DIR / "config.yaml"
        if config_file.exists():
            cfg = yaml.safe_load(config_file.read_text(encoding="utf-8"))
            if isinstance(cfg, dict) and cfg.get("developer") is True:
                return
    except Exception:
        pass

    # Nie zapisuj intentu dla samego intent_check/intent_remind
    if "intent_check.py" in relative or "intent_remind.py" in relative:
        return

    bdos_path = _normalize_bdos_path(relative, normalized)

    # Auto-zapisz intent
    saved = _auto_save_intent(bdos_path, tool_input, tool_name)

    # Zapisz do .intent_pending (UserPromptSubmit hook potwierdzi Claude'owi)
    _add_pending(bdos_path)

    if saved:
        print(f"[BDOS] Intent auto-zapisany dla {bdos_path}")
    else:
        print(f"[BDOS] Plik core zmieniony: {bdos_path}")


if __name__ == "__main__":
    main()
