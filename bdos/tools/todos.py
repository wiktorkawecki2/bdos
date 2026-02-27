"""TODO system — zadania i checklisty per konto Google Ads."""

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml


def _todos_path() -> Path:
    """Ścieżka do pliku todos.yaml w przestrzeni użytkownika."""
    return Path(__file__).parent.parent.parent / "my" / "todos.yaml"


def _load() -> dict:
    path = _todos_path()
    if not path.exists():
        return {"tasks": [], "checklists": {}, "checklist_done": {}}
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    data.setdefault("tasks", [])
    data.setdefault("checklists", {})
    data.setdefault("checklist_done", {})
    return data


def _save(data: dict) -> None:
    path = _todos_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def add_task(
    account: str,
    title: str,
    due: str | None = None,
    priority: str = "normal",
    note: str = "",
) -> dict:
    """Dodaj zadanie. Zwraca dodany task."""
    data = _load()
    task = {
        "account": account,
        "title": title,
        "due": due,
        "priority": priority,
        "created": date.today().isoformat(),
        "done": False,
    }
    if note:
        task["note"] = note
    data["tasks"].append(task)
    _save(data)
    return task


def complete_task(account: str, title_fragment: str) -> dict | None:
    """Oznacz zadanie jako done. Szuka po fragmencie tytułu. Zwraca task lub None."""
    data = _load()
    for task in data["tasks"]:
        if task.get("done"):
            continue
        if task["account"] == account and title_fragment.lower() in task["title"].lower():
            task["done"] = True
            task["done_date"] = date.today().isoformat()
            _save(data)
            return task
    return None


def remove_task(account: str, title_fragment: str) -> dict | None:
    """Usuń zadanie. Zwraca usunięty task lub None."""
    data = _load()
    for i, task in enumerate(data["tasks"]):
        if task["account"] == account and title_fragment.lower() in task["title"].lower():
            removed = data["tasks"].pop(i)
            _save(data)
            return removed
    return None


def get_tasks(account: str | None = None, include_done: bool = False) -> list[dict]:
    """Pobierz zadania. Opcjonalnie filtruj po koncie."""
    data = _load()
    tasks = data["tasks"]
    if not include_done:
        tasks = [t for t in tasks if not t.get("done")]
    if account:
        tasks = [t for t in tasks if t["account"] == account]
    return sorted(tasks, key=lambda t: (
        t.get("due") or "9999-99-99",
        0 if t.get("priority") == "high" else 1,
        t["account"],
    ))


def get_overdue() -> list[dict]:
    """Zadania po terminie."""
    today = date.today().isoformat()
    return [t for t in get_tasks() if t.get("due") and t["due"] < today]


def get_due_today() -> list[dict]:
    """Zadania z terminem na dziś."""
    today = date.today().isoformat()
    return [t for t in get_tasks() if t.get("due") == today]


def get_due_this_week() -> list[dict]:
    """Zadania na ten tydzień (pon-niedz)."""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return [
        t for t in get_tasks()
        if t.get("due") and monday.isoformat() <= t["due"] <= sunday.isoformat()
    ]


def get_due_next_week() -> list[dict]:
    """Zadania na następny tydzień."""
    today = date.today()
    next_monday = today - timedelta(days=today.weekday()) + timedelta(weeks=1)
    next_sunday = next_monday + timedelta(days=6)
    return [
        t for t in get_tasks()
        if t.get("due") and next_monday.isoformat() <= t["due"] <= next_sunday.isoformat()
    ]


def get_no_date() -> list[dict]:
    """Zadania bez terminu."""
    return [t for t in get_tasks() if not t.get("due")]


# --- Checklisty cykliczne ---

def set_checklist(period: str, items: list[str]) -> None:
    """Ustaw checklistę (weekly/monthly/quarterly)."""
    data = _load()
    data["checklists"][period] = items
    _save(data)


def add_checklist_item(period: str, item: str) -> None:
    """Dodaj pozycję do checklisty."""
    data = _load()
    data["checklists"].setdefault(period, [])
    data["checklists"][period].append(item)
    _save(data)


def remove_checklist_item(period: str, item_fragment: str) -> str | None:
    """Usuń pozycję z checklisty. Zwraca usuniętą lub None."""
    data = _load()
    items = data["checklists"].get(period, [])
    for i, item in enumerate(items):
        if item_fragment.lower() in item.lower():
            removed = items.pop(i)
            _save(data)
            return removed
    return None


def _checklist_key(period: str) -> str:
    """Klucz resetu checklisty: weekly=rok-tydzień, monthly=rok-miesiąc, quarterly=rok-kwartał."""
    today = date.today()
    if period == "weekly":
        return f"{today.year}-W{today.isocalendar()[1]:02d}"
    elif period == "monthly":
        return f"{today.year}-{today.month:02d}"
    elif period == "quarterly":
        q = (today.month - 1) // 3 + 1
        return f"{today.year}-Q{q}"
    return f"{today.year}-{today.month:02d}"


def get_checklist_status(period: str) -> list[dict]:
    """Pobierz checklistę z oznaczeniem done/not done. Auto-reset przy nowym okresie."""
    data = _load()
    items = data["checklists"].get(period, [])
    if not items:
        return []

    key = _checklist_key(period)
    done_items = data["checklist_done"].get(period, {})

    # Auto-reset: jeśli klucz się zmienił, wyczyść done
    if done_items.get("_period_key") != key:
        done_items = {"_period_key": key}
        data["checklist_done"][period] = done_items
        _save(data)

    return [
        {"item": item, "done": done_items.get(item, False)}
        for item in items
    ]


def toggle_checklist_item(period: str, item_fragment: str, done: bool = True) -> str | None:
    """Oznacz/odznacz pozycję checklisty. Zwraca nazwę pozycji lub None."""
    data = _load()
    items = data["checklists"].get(period, [])
    key = _checklist_key(period)

    done_items = data["checklist_done"].setdefault(period, {"_period_key": key})
    if done_items.get("_period_key") != key:
        done_items.clear()
        done_items["_period_key"] = key

    for item in items:
        if item_fragment.lower() in item.lower():
            done_items[item] = done
            _save(data)
            return item
    return None


def summary() -> dict[str, Any]:
    """Podsumowanie: ile zaległych, ile na ten tydzień, status checklist."""
    overdue = get_overdue()
    this_week = get_due_this_week()
    next_week = get_due_next_week()
    no_date = get_no_date()

    checklists = {}
    for period in ["weekly", "monthly", "quarterly"]:
        status = get_checklist_status(period)
        if status:
            done_count = sum(1 for s in status if s["done"])
            checklists[period] = {"total": len(status), "done": done_count}

    return {
        "overdue": len(overdue),
        "this_week": len(this_week),
        "next_week": len(next_week),
        "no_date": len(no_date),
        "checklists": checklists,
    }
