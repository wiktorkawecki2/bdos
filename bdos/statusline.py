"""Status line dla Claude Code — pasek na dole terminala.

Wywoływany jako statusLine.command w .claude/settings.json.
Czyta JSON ze stdin, wypisuje jeden wiersz z ANSI kolorami na stdout.
"""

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
    """Zadania na dziś + zaległe."""
    try:
        from bdos.tools.todos import get_overdue, get_due_today
        overdue = get_overdue()
        due_today = get_due_today()
        total = len(overdue) + len(due_today)
        if total == 0:
            return None
        if overdue:
            return _red(f"\u26a0 {len(overdue)} zaleg\u0142e") + f" + {len(due_today)} dzi\u015b" if due_today else _red(f"\u26a0 {len(overdue)} zaleg\u0142e")
        return f"{total} zada\u0144 dzi\u015b"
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

    parts: list[str] = [_bold("BDOS AI")]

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
