"""Status line dla Claude Code — pasek na dole terminala.

Wywoływany jako statusLine.command w .claude/settings.json.
Czyta JSON ze stdin, wypisuje jeden wiersz z ANSI kolorami na stdout.
"""
try:
    import bdos  # noqa: F401 — guard: cicho wyjdź gdy pakiet nie zainstalowany
except ImportError:
    raise SystemExit(0)

import json
import sys


def _ansi(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m"


def _bold(text: str) -> str:
    return _ansi("1", text)


def _green(text: str) -> str:
    return _ansi("32", text)


def _yellow(text: str) -> str:
    return _ansi("33", text)


def _red(text: str) -> str:
    return _ansi("31", text)


def _dim(text: str) -> str:
    return _ansi("2", text)


def _logo() -> str:
    """BDOS.ai — zielony badge jak logo."""
    return "\033[1;92;40m BDOS\033[0;32;40m.ai \033[0m"


def _accounts_section() -> str | None:
    """Liczba kont z Registry."""
    try:
        from bdos.core.registry import Registry
        reg = Registry()
        count = len(reg.all())
        return f"{count} kont"
    except Exception:
        return None


def _todo_section() -> str | None:
    """Zadania: zaległe/dziś (czerwone) lub nadchodzące."""
    try:
        from bdos.tools.todos import get_overdue, get_due_today, get_tasks
        overdue = get_overdue()
        due_today = get_due_today()
        urgent = len(overdue) + len(due_today)
        if urgent > 0:
            if overdue:
                return _red(f"\u26a0 {urgent} dzi\u015b")
            return f"{urgent} dzi\u015b"
        # Nadchodzące (pending, nie-overdue, nie-dziś)
        all_pending = get_tasks()
        upcoming = len(all_pending) - urgent
        if upcoming > 0:
            return f"{upcoming} zadanie wkr\u00f3tce" if upcoming == 1 else f"{upcoming} zada\u0144 wkr\u00f3tce"
        return None
    except Exception:
        return None


def _context_bar(remaining_pct: float) -> str:
    """Pasek zużycia kontekstu. Pokazuje ile ZAJĘTE (nie ile wolne)."""
    # remaining_pct = ile zostało. Odwracamy na "ile zużyte".
    # Skalujemy: 80% remaining = 0% zużyte, 0% remaining = 100% zużyte
    used = min(100, max(0, (80 - remaining_pct) / 80 * 100))
    filled = round(used / 100 * 8)
    bar = "\u25b0" * filled + "\u25b1" * (8 - filled)

    pct = round(used)
    if pct < 40:
        color_bar = _green(bar)
    elif pct < 70:
        color_bar = _yellow(bar)
    else:
        color_bar = _red(bar)

    return f"ctx {color_bar} {pct}%"


def main() -> None:
    import platform
    if platform.system() == "Windows":
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}

    parts: list[str] = [_logo()]

    # Todo
    todo = _todo_section()
    if todo:
        parts.append(todo)

    # Kontekst
    try:
        remaining = data.get("context_window", {}).get("remaining_percentage", 0)
        if remaining:
            parts.append(_context_bar(float(remaining)))
    except Exception:
        pass

    sys.stdout.write(" \u2502 ".join(parts))


if __name__ == "__main__":
    main()
