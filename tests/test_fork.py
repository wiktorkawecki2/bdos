"""Testy fork mode — is_fork_mode, fork_init, fork_update, helpery."""

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml

from bdos.updater import (
    is_fork_mode,
    _check_uncommitted_changes,
    _modify_gitignore_for_fork,
    _is_upstream_url,
    _has_credentials_in_files,
    _save_overwritten_changes,
    get_overwritten_changes,
    fork_init,
    fork_update,
    CONFIG_FILE,
    GITIGNORE_FILE,
    OVERWRITTEN_CHANGES_FILE,
    MY_DIR,
    PROJECT_ROOT,
    load_config,
    save_config,
)


@pytest.fixture
def tmp_project(tmp_path, monkeypatch):  # noqa: C901
    """Tymczasowy projekt z git repo do testów fork mode."""
    # Ustaw ścieżki
    monkeypatch.setattr("bdos.updater.PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("bdos.updater.BDOS_PKG", tmp_path / "bdos")
    monkeypatch.setattr("bdos.updater.MY_DIR", tmp_path / "my")
    monkeypatch.setattr("bdos.updater.CONFIG_FILE", tmp_path / "bdos_config.yaml")
    monkeypatch.setattr("bdos.updater.GITIGNORE_FILE", tmp_path / ".gitignore")
    monkeypatch.setattr("bdos.updater.BACKUP_DIR", tmp_path / "_backup")
    monkeypatch.setattr("bdos.updater.INTENTS_FILE", tmp_path / "my" / "intents.yaml")
    monkeypatch.setattr("bdos.updater.UPDATE_SHA_FILE", tmp_path / "my" / ".last_update_sha")
    monkeypatch.setattr("bdos.updater.CLAUDE_MD", tmp_path / "CLAUDE.md")
    monkeypatch.setattr("bdos.updater.OVERWRITTEN_CHANGES_FILE", tmp_path / "my" / ".overwritten_changes.diff")
    monkeypatch.setattr("bdos.updater.TEMPLATE_FILE", tmp_path / "bdos" / "data" / "claude" / "CLAUDE_BASE.md")
    monkeypatch.setattr("bdos.updater.SKILLS_DIR", tmp_path / ".claude" / "skills")
    monkeypatch.setattr("bdos.updater.COMMANDS_DIR", tmp_path / ".claude" / "commands")

    # Stwórz podstawową strukturę
    (tmp_path / "bdos").mkdir()
    (tmp_path / "bdos" / "__init__.py").write_text('__version__ = "0.0.1"', encoding="utf-8")
    (tmp_path / "my").mkdir()

    return tmp_path


@pytest.fixture
def gitignore_content():
    """Typowa zawartość .gitignore BDOS."""
    return (
        "# Python\n"
        "__pycache__/\n"
        "*.py[cod]\n"
        "\n"
        "# Secrets\n"
        "credentials.yaml\n"
        "*.secret\n"
        "\n"
        "# Przestrzeń użytkownika\n"
        "my/\n"
        "\n"
        "# Lokalna konfiguracja\n"
        "bdos_config.yaml\n"
    )


# --- is_fork_mode ---

def test_is_fork_mode_default_false(tmp_project):
    """Domyślnie fork mode jest wyłączony."""
    assert is_fork_mode() is False


def test_is_fork_mode_true_when_config(tmp_project):
    """Fork mode True gdy config ma fork.enabled."""
    cfg = {"fork": {"enabled": True, "origin_url": "https://github.com/test/test.git"}}
    save_config(cfg)
    assert is_fork_mode() is True


def test_is_fork_mode_false_when_disabled(tmp_project):
    """Fork mode False gdy fork.enabled = false."""
    cfg = {"fork": {"enabled": False}}
    save_config(cfg)
    assert is_fork_mode() is False


def test_is_fork_mode_no_fork_key(tmp_project):
    """Fork mode False gdy brak klucza fork w config."""
    cfg = {"version": "0.0.1"}
    save_config(cfg)
    assert is_fork_mode() is False


# --- _check_uncommitted_changes ---

def test_check_uncommitted_clean(tmp_project, monkeypatch):
    """Czyste repo → pusta lista."""
    mock_result = MagicMock()
    mock_result.returncode = 0
    mock_result.stdout = ""
    monkeypatch.setattr("bdos.updater.subprocess.run", lambda *a, **kw: mock_result)

    assert _check_uncommitted_changes() == []


def test_check_uncommitted_dirty(tmp_project, monkeypatch):
    """Brudne repo → lista plików."""
    mock_result = MagicMock()
    mock_result.returncode = 0
    mock_result.stdout = " M bdos/cli.py\n?? new_file.py\n"
    monkeypatch.setattr("bdos.updater.subprocess.run", lambda *a, **kw: mock_result)

    result = _check_uncommitted_changes()
    assert len(result) == 2
    assert "M bdos/cli.py" in result[0]


def test_check_uncommitted_no_git(tmp_project, monkeypatch):
    """Brak gita → pusta lista."""
    def raise_fnf(*a, **kw):
        raise FileNotFoundError
    monkeypatch.setattr("bdos.updater.subprocess.run", raise_fnf)
    assert _check_uncommitted_changes() == []


# --- _modify_gitignore_for_fork ---

def test_modify_gitignore_comments_my(tmp_project, gitignore_content):
    """Komentuje my/ w .gitignore."""
    gitignore = tmp_project / ".gitignore"
    gitignore.write_text(gitignore_content, encoding="utf-8")

    result = _modify_gitignore_for_fork()
    assert result is True

    content = gitignore.read_text(encoding="utf-8")
    assert "my/" not in [line.strip() for line in content.splitlines()]
    assert "# my/" in content


def test_modify_gitignore_comments_config(tmp_project, gitignore_content):
    """Komentuje bdos_config.yaml w .gitignore."""
    gitignore = tmp_project / ".gitignore"
    gitignore.write_text(gitignore_content, encoding="utf-8")

    _modify_gitignore_for_fork()

    content = gitignore.read_text(encoding="utf-8")
    assert "bdos_config.yaml" not in [line.strip() for line in content.splitlines()]
    assert "# bdos_config.yaml" in content


def test_modify_gitignore_idempotent(tmp_project, gitignore_content):
    """Drugie wywołanie nie zmienia pliku."""
    gitignore = tmp_project / ".gitignore"
    gitignore.write_text(gitignore_content, encoding="utf-8")

    _modify_gitignore_for_fork()
    first = gitignore.read_text(encoding="utf-8")

    result = _modify_gitignore_for_fork()
    assert result is False
    assert gitignore.read_text(encoding="utf-8") == first


def test_modify_gitignore_no_file(tmp_project):
    """Brak .gitignore → False."""
    assert _modify_gitignore_for_fork() is False


# --- _is_upstream_url ---

def test_is_upstream_liveads():
    assert _is_upstream_url("https://github.com/liveads-pl/BDOS-AI.git") is True


def test_is_upstream_krzysztof():
    assert _is_upstream_url("https://github.com/KrzysztofBycina/BDOS-AI.git") is True


def test_is_upstream_false():
    assert _is_upstream_url("https://github.com/some-user/my-bdos.git") is False


# --- _has_credentials_in_files ---

def test_has_credentials_detects():
    files = ["bdos/cli.py", "credentials.yaml", "my/CLAUDE.md"]
    result = _has_credentials_in_files(files)
    assert result == ["credentials.yaml"]


def test_has_credentials_secret():
    files = ["api.secret", "bdos/cli.py"]
    result = _has_credentials_in_files(files)
    assert result == ["api.secret"]


def test_has_credentials_clean():
    files = ["bdos/cli.py", "my/CLAUDE.md"]
    result = _has_credentials_in_files(files)
    assert result == []


# --- fork_init ---

def test_fork_init_success(tmp_project, monkeypatch):
    """Pełny fork_init — ustawia remoty, gitignore, config."""
    gitignore = tmp_project / ".gitignore"
    gitignore.write_text("my/\nbdos_config.yaml\n", encoding="utf-8")

    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        result = MagicMock()
        result.returncode = 0
        result.stdout = ""
        result.stderr = ""

        if cmd[:3] == ["git", "rev-parse", "--git-dir"]:
            result.stdout = ".git"
        elif cmd[:2] == ["git", "remote"] and "-v" in cmd:
            result.stdout = "origin\thttps://github.com/liveads-pl/BDOS-AI.git (fetch)\n"
        return result

    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_init("https://github.com/test/my-bdos.git")

    assert report["success"] is True
    assert len(report["errors"]) == 0
    assert len(report["steps"]) > 0
    assert is_fork_mode() is True


def test_fork_init_blocks_double_init(tmp_project, monkeypatch):
    """Podwójna inicjalizacja → error."""
    cfg = {"fork": {"enabled": True, "origin_url": "https://github.com/test/test.git"}}
    save_config(cfg)

    # Mock git check — potrzebny bo tmp_path nie jest prawdziwym repo
    def fake_run(cmd, *args, **kwargs):
        result = MagicMock()
        result.returncode = 0
        result.stdout = ".git"
        return result
    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_init("https://github.com/test/another.git")
    assert report["success"] is False
    assert len(report["errors"]) > 0
    assert "podłączone" in report["errors"][0].lower() or "aktywn" in report["errors"][0].lower()


def test_fork_init_no_git(tmp_project, monkeypatch):
    """Brak gita → error."""
    def raise_fnf(*a, **kw):
        raise FileNotFoundError
    monkeypatch.setattr("bdos.updater.subprocess.run", raise_fnf)

    report = fork_init("https://github.com/test/test.git")
    assert report["success"] is False
    assert any("Git" in e for e in report["errors"])


def test_fork_init_invalid_url(tmp_project, monkeypatch):
    """Nieprawidłowy URL → error."""
    def fake_run(cmd, *args, **kwargs):
        result = MagicMock()
        result.returncode = 0
        result.stdout = ".git"
        return result
    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_init("not-a-url")
    assert report["success"] is False
    assert any("Nieprawidłowy" in e for e in report["errors"])


# --- fork_update ---

def test_fork_update_blocks_wrong_branch(tmp_project, monkeypatch):
    """Klient na feature branch → blokada."""
    cfg = {"fork": {"enabled": True}}
    save_config(cfg)

    def fake_run(cmd, *args, **kwargs):
        result = MagicMock()
        result.returncode = 0
        result.stdout = "feature-xyz"
        result.stderr = ""
        return result
    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_update()
    assert report["success"] is False
    assert report["merge_status"] == "wrong_branch"


def test_fork_update_blocks_uncommitted(tmp_project, monkeypatch):
    """Uncommitted changes → blokada."""
    cfg = {"fork": {"enabled": True}}
    save_config(cfg)

    call_idx = {"i": 0}

    def fake_run(cmd, *args, **kwargs):
        call_idx["i"] += 1
        result = MagicMock()
        result.returncode = 0
        result.stderr = ""
        # First call: branch check → master
        if call_idx["i"] == 1:
            result.stdout = "master"
        # Second call: git status --porcelain → dirty
        else:
            result.stdout = " M bdos/cli.py\n"
        return result
    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_update()
    assert report["success"] is False
    assert report["merge_status"] == "blocked"
    assert report.get("uncommitted_block")


def test_fork_update_clean_merge(tmp_project, monkeypatch):
    """Clean merge — bez konfliktów."""
    cfg = {"fork": {"enabled": True}}
    save_config(cfg)

    # Stwórz CLAUDE_BASE.md żeby regenerate nie crashował
    template_dir = tmp_project / "bdos" / "data" / "claude"
    template_dir.mkdir(parents=True, exist_ok=True)
    (template_dir / "CLAUDE_BASE.md").write_text("# BDOS\n<!-- CLAUDE_USER -->", encoding="utf-8")

    call_idx = {"i": 0}
    expected_calls = [
        # branch check: git rev-parse --abbrev-ref HEAD
        {"returncode": 0, "stdout": "master", "stderr": ""},
        # _check_uncommitted_changes: git status --porcelain
        {"returncode": 0, "stdout": "", "stderr": ""},
        # credentials check: git diff --cached --name-only
        {"returncode": 0, "stdout": "", "stderr": ""},
        # backup: (no subprocess)
        # _get_head_sha: git rev-parse HEAD
        {"returncode": 0, "stdout": "aaa111aaa111aaa111aaa111aaa111aaa111aaa1", "stderr": ""},
        # fetch upstream: git fetch upstream
        {"returncode": 0, "stdout": "", "stderr": ""},
        # _get_upstream_branch: git symbolic-ref
        {"returncode": 0, "stdout": "refs/remotes/upstream/master", "stderr": ""},
        # diff files changed: git diff --name-only HEAD...upstream/master
        {"returncode": 0, "stdout": "bdos/cli.py\nbdos/core/client.py\n", "stderr": ""},
        # merge: git merge upstream/master --no-edit
        {"returncode": 0, "stdout": "", "stderr": ""},
        # pip install
        {"returncode": 0, "stdout": "", "stderr": ""},
        # _get_head_sha after
        {"returncode": 0, "stdout": "bbb222bbb222bbb222bbb222bbb222bbb222bbb2", "stderr": ""},
        # pytest
        {"returncode": 0, "stdout": "5 passed", "stderr": ""},
    ]

    def fake_run(cmd, *args, **kwargs):
        idx = call_idx["i"]
        call_idx["i"] += 1
        result = MagicMock()
        if idx < len(expected_calls):
            result.returncode = expected_calls[idx]["returncode"]
            result.stdout = expected_calls[idx]["stdout"]
            result.stderr = expected_calls[idx]["stderr"]
        else:
            result.returncode = 0
            result.stdout = ""
            result.stderr = ""
        return result

    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_update()
    assert report["success"] is True
    assert report["merge_status"] == "clean"
    assert len(report["conflicts_resolved"]) == 0


def test_fork_update_conflict_resolution(tmp_project, monkeypatch):
    """Konflikty w core — upstream wygrywa."""
    cfg = {"fork": {"enabled": True}}
    save_config(cfg)

    template_dir = tmp_project / "bdos" / "data" / "claude"
    template_dir.mkdir(parents=True, exist_ok=True)
    (template_dir / "CLAUDE_BASE.md").write_text("# BDOS\n<!-- CLAUDE_USER -->", encoding="utf-8")

    call_idx = {"i": 0}

    def fake_run(cmd, *args, **kwargs):
        idx = call_idx["i"]
        call_idx["i"] += 1
        result = MagicMock()
        result.returncode = 0
        result.stdout = ""
        result.stderr = ""

        cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)

        if "abbrev-ref" in cmd_str:
            result.stdout = "master"
        elif "status --porcelain" in cmd_str:
            result.stdout = ""  # clean
        elif "diff --cached" in cmd_str:
            result.stdout = ""  # no staged credentials
        elif "rev-parse HEAD" in cmd_str:
            result.stdout = "aaa111" * 7
        elif "fetch upstream" in cmd_str:
            pass  # OK
        elif "symbolic-ref" in cmd_str:
            result.stdout = "refs/remotes/upstream/master"
        elif "diff --name-only" in cmd_str and "HEAD..." in cmd_str:
            result.stdout = "bdos/cli.py\n"
        elif "merge" in cmd_str:
            result.returncode = 1  # conflict!
        elif "diff-filter=U" in cmd_str:
            result.stdout = "bdos/cli.py\n"
        elif "diff" in cmd_str and "upstream/" in cmd_str and "--" in cmd_str:
            result.stdout = "diff --git a/bdos/cli.py b/bdos/cli.py\n--- a/bdos/cli.py\n+++ b/bdos/cli.py\n@@ -1 +1 @@\n-old\n+new\n"
        elif "checkout --theirs" in cmd_str:
            pass
        elif cmd_str.startswith('"') or "pip" in cmd_str:
            pass
        elif "pytest" in cmd_str:
            result.stdout = "5 passed"

        return result

    monkeypatch.setattr("bdos.updater.subprocess.run", fake_run)

    report = fork_update()
    assert report["success"] is True
    assert report["merge_status"] == "conflicts"
    assert "bdos/cli.py" in report["conflicts_resolved"]
    assert len(report["client_changes_overwritten"]) > 0
    assert "diff" in report["client_changes_overwritten"][0]

    # Plik z diffami powinien istnieć
    diff_file = tmp_project / "my" / ".overwritten_changes.diff"
    assert diff_file.exists()
    content = diff_file.read_text(encoding="utf-8")
    assert "bdos/cli.py" in content
    assert "diff --git" in content


# --- _save_overwritten_changes / get_overwritten_changes ---

def test_save_and_read_overwritten(tmp_project):
    """Zapis i odczyt nadpisanych zmian."""
    changes = [
        {"file": "bdos/cli.py", "diff": "diff --git a/bdos/cli.py\n-old\n+new"},
        {"file": "bdos/core/client.py", "diff": "diff --git a/bdos/core/client.py\n-x\n+y"},
    ]
    _save_overwritten_changes(changes)

    files = get_overwritten_changes()
    assert files is not None
    assert len(files) == 2
    assert "bdos/cli.py" in files
    assert "bdos/core/client.py" in files


def test_get_overwritten_no_file(tmp_project):
    """Brak pliku → None."""
    assert get_overwritten_changes() is None


def test_overwritten_file_contains_full_diff(tmp_project):
    """Plik zawiera pełny diff, nie preview."""
    long_diff = "diff --git a/bdos/cli.py\n" + "+" * 2000
    changes = [{"file": "bdos/cli.py", "diff": long_diff}]
    _save_overwritten_changes(changes)

    diff_file = tmp_project / "my" / ".overwritten_changes.diff"
    content = diff_file.read_text(encoding="utf-8")
    assert "+" * 2000 in content
