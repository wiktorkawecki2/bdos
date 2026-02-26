"""Testy modułu todos."""

import pytest
from pathlib import Path
from unittest.mock import patch
from bdos.tools.todos import (
    _load, _save, _todos_path,
    add_task, complete_task, remove_task, get_tasks,
    get_overdue, get_due_this_week, get_due_next_week, get_no_date,
    set_checklist, add_checklist_item, remove_checklist_item,
    get_checklist_status, toggle_checklist_item,
    summary,
)


@pytest.fixture
def todos_file(tmp_path):
    """Podmień ścieżkę todos.yaml na tymczasową."""
    fake_path = tmp_path / "todos.yaml"
    with patch("bdos.tools.todos._todos_path", return_value=fake_path):
        yield fake_path


class TestTasks:
    def test_add_task(self, todos_file):
        task = add_task("test-account", "Sprawdzić CPA", due="2026-03-01", priority="high")
        assert task["account"] == "test-account"
        assert task["title"] == "Sprawdzić CPA"
        assert task["due"] == "2026-03-01"
        assert task["priority"] == "high"
        assert task["done"] is False

    def test_add_task_with_note(self, todos_file):
        task = add_task("test-account", "Test", note="Notatka")
        assert task["note"] == "Notatka"

    def test_add_task_no_due(self, todos_file):
        task = add_task("test-account", "Bez terminu")
        assert task["due"] is None

    def test_get_tasks(self, todos_file):
        add_task("account-a", "Task A")
        add_task("account-b", "Task B")
        assert len(get_tasks()) == 2

    def test_get_tasks_filter_account(self, todos_file):
        add_task("account-a", "Task A")
        add_task("account-b", "Task B")
        assert len(get_tasks(account="account-a")) == 1

    def test_complete_task(self, todos_file):
        add_task("test-account", "Sprawdzić CPA")
        result = complete_task("test-account", "CPA")
        assert result is not None
        assert result["done"] is True
        assert len(get_tasks()) == 0  # done tasks hidden by default

    def test_complete_task_not_found(self, todos_file):
        add_task("test-account", "Task A")
        result = complete_task("test-account", "nieistniejące")
        assert result is None

    def test_remove_task(self, todos_file):
        add_task("test-account", "Do usunięcia")
        result = remove_task("test-account", "usunięcia")
        assert result is not None
        assert len(get_tasks()) == 0

    def test_get_tasks_include_done(self, todos_file):
        add_task("test-account", "Task")
        complete_task("test-account", "Task")
        assert len(get_tasks(include_done=True)) == 1
        assert len(get_tasks(include_done=False)) == 0

    def test_get_no_date(self, todos_file):
        add_task("test-account", "Z datą", due="2026-03-01")
        add_task("test-account", "Bez daty")
        assert len(get_no_date()) == 1
        assert get_no_date()[0]["title"] == "Bez daty"


class TestOverdue:
    def test_overdue(self, todos_file):
        add_task("test-account", "Stare", due="2020-01-01")
        add_task("test-account", "Przyszłe", due="2099-12-31")
        overdue = get_overdue()
        assert len(overdue) == 1
        assert overdue[0]["title"] == "Stare"


class TestChecklists:
    def test_set_checklist(self, todos_file):
        set_checklist("monthly", ["Item A", "Item B"])
        status = get_checklist_status("monthly")
        assert len(status) == 2
        assert all(not s["done"] for s in status)

    def test_add_checklist_item(self, todos_file):
        set_checklist("weekly", ["Item A"])
        add_checklist_item("weekly", "Item B")
        status = get_checklist_status("weekly")
        assert len(status) == 2

    def test_remove_checklist_item(self, todos_file):
        set_checklist("weekly", ["Item A", "Item B"])
        removed = remove_checklist_item("weekly", "item a")
        assert removed == "Item A"
        status = get_checklist_status("weekly")
        assert len(status) == 1

    def test_toggle_checklist_item(self, todos_file):
        set_checklist("monthly", ["Raport", "Analiza"])
        toggle_checklist_item("monthly", "raport", done=True)
        status = get_checklist_status("monthly")
        raport = [s for s in status if s["item"] == "Raport"][0]
        assert raport["done"] is True

    def test_toggle_checklist_item_uncheck(self, todos_file):
        set_checklist("monthly", ["Raport"])
        toggle_checklist_item("monthly", "raport", done=True)
        toggle_checklist_item("monthly", "raport", done=False)
        status = get_checklist_status("monthly")
        assert status[0]["done"] is False

    def test_empty_checklist(self, todos_file):
        status = get_checklist_status("monthly")
        assert status == []


class TestSummary:
    def test_summary_empty(self, todos_file):
        s = summary()
        assert s["overdue"] == 0
        assert s["this_week"] == 0
        assert s["checklists"] == {}

    def test_summary_with_data(self, todos_file):
        add_task("test-account", "Stare", due="2020-01-01")
        set_checklist("monthly", ["A", "B"])
        toggle_checklist_item("monthly", "A", done=True)
        s = summary()
        assert s["overdue"] == 1
        assert s["checklists"]["monthly"]["done"] == 1
        assert s["checklists"]["monthly"]["total"] == 2
