"""Testy systemu intentów — SHA tracking, pending detection, hooks."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import yaml

from bdos.updater import (
    _get_head_sha,
    save_update_sha,
    _read_update_sha,
    _read_intents,
    get_pending_intents,
    MY_DIR,
    PROJECT_ROOT,
)
from bdos.intent_check import (
    _add_pending, _to_relative, _read_intents as _check_read_intents,
    _save_intents, _auto_save_intent, _extract_code_snippet, _extract_where,
    PENDING_FILE,
)
from bdos.intent_remind import _read_pending


@pytest.fixture
def tmp_my(tmp_path, monkeypatch):
    """Tymczasowy katalog my/ do testów."""
    my_dir = tmp_path / "my"
    my_dir.mkdir()
    monkeypatch.setattr("bdos.updater.MY_DIR", my_dir)
    monkeypatch.setattr("bdos.updater.INTENTS_FILE", my_dir / "intents.yaml")
    monkeypatch.setattr("bdos.updater.UPDATE_SHA_FILE", my_dir / ".last_update_sha")
    return my_dir


# --- _get_head_sha ---

def test_get_head_sha_returns_string():
    """W repozytorium git powinien zwrócić SHA."""
    sha = _get_head_sha()
    # Jesteśmy w repozytorium git, więc powinno zadziałać
    assert sha is not None
    assert len(sha) == 40  # pełny SHA


def test_get_head_sha_no_git(monkeypatch):
    """Brak gita → None."""
    def fake_run(*args, **kwargs):
        raise FileNotFoundError("git not found")
    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)
    assert _get_head_sha() is None


def test_get_head_sha_bad_returncode(monkeypatch):
    """Git zwraca błąd → None."""
    mock_result = MagicMock()
    mock_result.returncode = 128
    mock_result.stdout = ""
    monkeypatch.setattr("bdos.updater.subprocess.run", lambda *a, **kw: mock_result)
    assert _get_head_sha() is None


# --- save_update_sha / _read_update_sha ---

def test_save_and_read_sha(tmp_my):
    """Round-trip: zapis i odczyt SHA."""
    save_update_sha("abc123", "def456")
    before, after = _read_update_sha()
    assert before == "abc123"
    assert after == "def456"


def test_read_sha_no_file(tmp_my):
    """Brak pliku → (None, None)."""
    before, after = _read_update_sha()
    assert before is None
    assert after is None


def test_save_sha_none_values(tmp_my):
    """None wartości → pomijane w pliku."""
    save_update_sha(None, "def456")
    before, after = _read_update_sha()
    assert before is None
    assert after == "def456"


# --- _read_intents ---

def test_read_intents_empty(tmp_my):
    """Brak pliku → pusta lista."""
    assert _read_intents() == []


def test_read_intents_with_data(tmp_my):
    """Poprawny plik → lista intentów."""
    intents = [
        {"file": "bdos/core/client.py", "goal": "Retry na timeout", "date": "2026-02-25"},
        {"file": "bdos/cli.py", "goal": "Nowa komenda", "date": "2026-02-25"},
    ]
    intents_file = tmp_my / "intents.yaml"
    intents_file.write_text(yaml.dump(intents, allow_unicode=True), encoding="utf-8")
    result = _read_intents()
    assert len(result) == 2
    assert result[0]["file"] == "bdos/core/client.py"


def test_read_intents_invalid_yaml(tmp_my):
    """Uszkodzony YAML → pusta lista."""
    intents_file = tmp_my / "intents.yaml"
    intents_file.write_text(": invalid: [yaml", encoding="utf-8")
    assert _read_intents() == []


def test_read_intents_not_a_list(tmp_my):
    """YAML z dict zamiast listy → pusta lista."""
    intents_file = tmp_my / "intents.yaml"
    intents_file.write_text("key: value\n", encoding="utf-8")
    assert _read_intents() == []


# --- get_pending_intents ---

def test_pending_intents_returns_all(tmp_my):
    """Po update (różne SHA) → zwraca WSZYSTKIE intenty."""
    save_update_sha("aaa111", "bbb222")

    intents = [
        {"file": "bdos/core/client.py", "goal": "Retry"},
        {"file": "bdos/cli.py", "goal": "Nowa komenda"},
    ]
    (tmp_my / "intents.yaml").write_text(
        yaml.dump(intents, allow_unicode=True), encoding="utf-8"
    )

    pending = get_pending_intents()
    assert len(pending) == 2
    assert pending[0]["file"] == "bdos/core/client.py"
    assert pending[1]["file"] == "bdos/cli.py"


def test_pending_intents_already_in_code(tmp_my, tmp_path, monkeypatch):
    """Intent z kodem który już jest w pliku → status already_in_code."""
    save_update_sha("aaa111", "bbb222")

    # Stwórz "plik core" z kodem
    bdos_dir = tmp_path / "bdos" / "core"
    bdos_dir.mkdir(parents=True)
    (bdos_dir / "client.py").write_text(
        "def query():\n    for attempt in range(3):\n        return self._client.search(query)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("bdos.updater.PROJECT_ROOT", tmp_path)

    intents = [{
        "file": "bdos/core/client.py",
        "goal": "Retry 3x",
        "code": "for attempt in range(3):\n    return self._client.search(query)",
    }]
    (tmp_my / "intents.yaml").write_text(
        yaml.dump(intents, allow_unicode=True), encoding="utf-8"
    )

    pending = get_pending_intents()
    assert len(pending) == 1
    assert pending[0].get("status") == "already_in_code"


def test_pending_intents_not_in_code(tmp_my, tmp_path, monkeypatch):
    """Intent z kodem którego NIE ma w pliku → brak statusu."""
    save_update_sha("aaa111", "bbb222")

    bdos_dir = tmp_path / "bdos" / "core"
    bdos_dir.mkdir(parents=True)
    (bdos_dir / "client.py").write_text("def query():\n    pass\n", encoding="utf-8")
    monkeypatch.setattr("bdos.updater.PROJECT_ROOT", tmp_path)

    intents = [{
        "file": "bdos/core/client.py",
        "goal": "Retry 3x",
        "code": "for attempt in range(3):\n    return self._client.search(query)",
    }]
    (tmp_my / "intents.yaml").write_text(
        yaml.dump(intents, allow_unicode=True), encoding="utf-8"
    )

    pending = get_pending_intents()
    assert len(pending) == 1
    assert "status" not in pending[0]


def test_pending_intents_no_sha_file(tmp_my):
    """Brak pliku SHA → pusta lista."""
    intents = [{"file": "bdos/core/client.py", "goal": "Retry"}]
    (tmp_my / "intents.yaml").write_text(
        yaml.dump(intents, allow_unicode=True), encoding="utf-8"
    )
    assert get_pending_intents() == []


def test_pending_intents_no_intents_file(tmp_my):
    """Brak intents.yaml → pusta lista."""
    save_update_sha("aaa111", "bbb222")
    assert get_pending_intents() == []


def test_pending_intents_same_sha(tmp_my):
    """Identyczne SHA before/after → pusta lista (brak zmian)."""
    save_update_sha("aaa111", "aaa111")
    intents = [{"file": "bdos/core/client.py", "goal": "Retry"}]
    (tmp_my / "intents.yaml").write_text(
        yaml.dump(intents, allow_unicode=True), encoding="utf-8"
    )
    assert get_pending_intents() == []


# --- intent_check.py (hook) ---

@pytest.fixture
def tmp_pending(tmp_path, monkeypatch):
    """Tymczasowy katalog my/ dla intent_check i intent_remind."""
    my_dir = tmp_path / "my"
    my_dir.mkdir()
    pending = my_dir / ".intent_pending"
    intents = my_dir / "intents.yaml"
    monkeypatch.setattr("bdos.intent_check.PENDING_FILE", pending)
    monkeypatch.setattr("bdos.intent_check.PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("bdos.intent_check.MY_DIR", my_dir)
    monkeypatch.setattr("bdos.intent_check.INTENTS_FILE", intents)
    monkeypatch.setattr("bdos.intent_remind.PENDING_FILE", pending)
    monkeypatch.setattr("bdos.intent_remind.INTENTS_FILE", intents)
    monkeypatch.setattr("bdos.intent_remind.MY_DIR", my_dir)
    monkeypatch.setattr("bdos.intent_remind.CONFIG_FILE", my_dir / "config.yaml")
    return my_dir


# --- intent_check.py (PostToolUse hook) ---

def test_intent_check_subprocess_bdos_file():
    """Plik w bdos/ → nie crashuje (subprocess). W developer mode → cisza."""
    input_data = json.dumps({
        "tool_name": "Edit",
        "tool_input": {
            "file_path": "/project/bdos/core/client.py",
            "old_string": "old", "new_string": "new",
        },
    })
    result = subprocess.run(
        [sys.executable, "-m", "bdos.intent_check"],
        input=input_data, capture_output=True, text=True,
        cwd=str(PROJECT_ROOT),
    )
    # W developer mode hook wychodzi wcześnie (cisza). W normalnym trybie drukuje.
    assert result.returncode == 0


def test_intent_check_subprocess_non_bdos_file():
    """Plik poza bdos/ → cisza (subprocess)."""
    input_data = json.dumps({
        "tool_name": "Edit",
        "tool_input": {"file_path": "/project/my/CLAUDE.md"},
    })
    result = subprocess.run(
        [sys.executable, "-m", "bdos.intent_check"],
        input=input_data, capture_output=True, text=True,
        cwd=str(PROJECT_ROOT),
    )
    assert result.stdout.strip() == ""


def test_intent_check_subprocess_invalid_json():
    """Niepoprawny JSON → cisza (brak crashu)."""
    result = subprocess.run(
        [sys.executable, "-m", "bdos.intent_check"],
        input="not json", capture_output=True, text=True,
        cwd=str(PROJECT_ROOT),
    )
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_intent_check_subprocess_windows_path():
    """Ścieżka Windows (backslash) w bdos/ → nie crashuje."""
    input_data = json.dumps({
        "tool_name": "Write",
        "tool_input": {"file_path": "C:\\project\\bdos\\cli.py", "content": "# test"},
    })
    result = subprocess.run(
        [sys.executable, "-m", "bdos.intent_check"],
        input=input_data, capture_output=True, text=True,
        cwd=str(PROJECT_ROOT),
    )
    assert result.returncode == 0


# --- _add_pending / _to_relative ---

def test_add_pending_creates_file(tmp_pending):
    """_add_pending tworzy plik z wpisem."""
    _add_pending("bdos/cli.py")
    pending = _read_pending()
    assert "bdos/cli.py" in pending


def test_add_pending_deduplicates(tmp_pending):
    """_add_pending nie dodaje duplikatów."""
    _add_pending("bdos/cli.py")
    _add_pending("bdos/cli.py")
    _add_pending("bdos/core/client.py")
    pending = _read_pending()
    assert len(pending) == 2


def test_to_relative_absolute_path():
    """_to_relative konwertuje absolutną ścieżkę."""
    root = str(PROJECT_ROOT).replace("\\", "/")
    result = _to_relative(f"{root}/bdos/cli.py")
    assert result == "bdos/cli.py"


def test_to_relative_already_relative():
    """_to_relative zostawia relatywną ścieżkę."""
    result = _to_relative("bdos/cli.py")
    assert result == "bdos/cli.py"


def test_to_relative_windows_path():
    """_to_relative obsługuje backslashe."""
    root = str(PROJECT_ROOT).replace("/", "\\")
    result = _to_relative(f"{root}\\bdos\\cli.py")
    assert result == "bdos/cli.py"


# --- intent_remind.py (UserPromptSubmit hook) ---

def test_remind_no_pending(tmp_pending):
    """Brak .intent_pending → cisza."""
    from bdos.intent_remind import main as remind_main
    import io
    from contextlib import redirect_stdout

    buf = io.StringIO()
    with redirect_stdout(buf):
        remind_main()
    assert buf.getvalue().strip() == ""


def test_remind_with_pending(tmp_pending):
    """Pending pliki → drukuje AUTO-INTENT info i czyści pending."""
    pending_file = tmp_pending / ".intent_pending"
    pending_file.write_text("bdos/cli.py\nbdos/core/client.py\n", encoding="utf-8")

    from bdos.intent_remind import main as remind_main
    import io
    from contextlib import redirect_stdout

    buf = io.StringIO()
    with redirect_stdout(buf):
        remind_main()

    output = buf.getvalue()
    assert "AUTO-INTENT" in output
    assert "bdos/cli.py" in output
    assert "bdos/core/client.py" in output
    # .intent_pending powinien zostać usunięty po powiadomieniu
    assert not pending_file.exists()


# --- intent_check.py — auto-save intents ---

def test_auto_save_intent_creates_new(tmp_pending):
    """Auto-save tworzy nowy intent w pustym pliku."""
    tool_input = {"file_path": "bdos/cli.py", "old_string": "def foo():", "new_string": "def bar():"}
    saved = _auto_save_intent("bdos/cli.py", tool_input, "Edit")
    assert saved is True
    intents = _check_read_intents()
    assert len(intents) == 1
    assert intents[0]["file"] == "bdos/cli.py"
    assert intents[0]["code"] == "def bar():"
    assert intents[0]["auto"] is True


def test_auto_save_intent_updates_existing(tmp_pending):
    """Auto-save aktualizuje istniejący intent dla tego samego pliku."""
    # Pierwszy zapis
    _auto_save_intent("bdos/cli.py", {"old_string": "a", "new_string": "b"}, "Edit")
    # Drugi zapis — powinien zaktualizować, nie dodać nowy
    _auto_save_intent("bdos/cli.py", {"old_string": "b", "new_string": "c"}, "Edit")
    intents = _check_read_intents()
    assert len(intents) == 1
    assert intents[0]["code"] == "c"


def test_auto_save_intent_multiple_files(tmp_pending):
    """Auto-save dla różnych plików → osobne intenty."""
    _auto_save_intent("bdos/cli.py", {"old_string": "a", "new_string": "b"}, "Edit")
    _auto_save_intent("bdos/core/client.py", {"old_string": "x", "new_string": "y"}, "Edit")
    intents = _check_read_intents()
    assert len(intents) == 2


def test_extract_code_snippet_edit():
    """Extract code z Edit → new_string."""
    tool_input = {"old_string": "old", "new_string": "new code here"}
    assert _extract_code_snippet(tool_input, "Edit") == "new code here"


def test_extract_code_snippet_write():
    """Extract code z Write → content (skrócone)."""
    tool_input = {"content": "line\n" * 100}
    result = _extract_code_snippet(tool_input, "Write")
    assert "+20 lines" in result  # 100 linii, limit 80


def test_extract_where_with_def():
    """Extract where z old_string z definicją funkcji."""
    tool_input = {"old_string": "def my_function(arg1, arg2):\n    pass"}
    result = _extract_where(tool_input, "Edit")
    assert "def my_function" in result


def test_extract_where_with_class():
    """Extract where z old_string z definicją klasy."""
    tool_input = {"old_string": "class MyClass:\n    pass"}
    result = _extract_where(tool_input, "Edit")
    assert "class MyClass" in result
