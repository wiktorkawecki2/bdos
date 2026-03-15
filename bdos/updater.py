"""Aktualizacja BDOS — regeneracja CLAUDE.md, sync komend, backup/restore.

Wywoływane z CLI: bdos update
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import yaml


# --- Ścieżki ---
# Plik leży w bdos/updater.py → parent = bdos/, parent.parent = projekt
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _find_uv() -> str | None:
    """Znajdź uv w PATH lub typowych lokalizacjach."""
    uv = shutil.which("uv")
    if uv:
        return uv
    # Typowe lokalizacje gdy uv nie jest w PATH (czysty bash bez profilu)
    candidates = [
        Path.home() / ".local" / "bin" / "uv",
        Path.home() / ".cargo" / "bin" / "uv",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return None
BDOS_PKG = PROJECT_ROOT / "bdos"
TEMPLATE_DIR = BDOS_PKG / "data" / "claude"
TEMPLATE_FILE = TEMPLATE_DIR / "CLAUDE_BASE.md"
TEMPLATE_COMMANDS = TEMPLATE_DIR / "commands"
TEMPLATE_SKILLS = TEMPLATE_DIR / "skills"
MY_DIR = PROJECT_ROOT / "my"
CLAUDE_MD = PROJECT_ROOT / "CLAUDE.md"
COMMANDS_DIR = PROJECT_ROOT / ".claude" / "commands"
SKILLS_DIR = PROJECT_ROOT / ".claude" / "skills"
SETTINGS_FILE = PROJECT_ROOT / ".claude" / "settings.json"
BACKUP_DIR = PROJECT_ROOT / "_backup"
CONFIG_FILE = PROJECT_ROOT / "bdos_config.yaml"
GITIGNORE_FILE = PROJECT_ROOT / ".gitignore"
OVERWRITTEN_CHANGES_FILE = MY_DIR / ".overwritten_changes.diff"
INTENTS_FILE = MY_DIR / "intents.yaml"
UPDATE_SHA_FILE = MY_DIR / ".last_update_sha"
BASE_PREFIX = "bdos-"

UPSTREAM_ORGS = ("liveads-pl", "KrzysztofBycina")
CREDENTIALS_PATTERNS = (
    "credentials", ".secret", "refresh_token",
    "config.yaml", "intents.yaml", ".overwritten_changes.diff",
    ".token", ".pem", ".key", "token.json",
)


# --- Konfiguracja ---

def load_config() -> dict:
    """Wczytaj bdos_config.yaml (tworzy domyślny jeśli brak)."""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return _default_config()


def save_config(cfg: dict) -> None:
    """Zapisz bdos_config.yaml."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def _default_config() -> dict:
    return {
        "version": _read_version(),
        "updated_at": date.today().isoformat(),
        "upstream_url": "https://github.com/liveads-pl/BDOS-AI.git",
        "migrated": False,
        "claude_md": {
            "include_user": True,
            "knowledge_auto_scan": True,
        },
        "commands": {
            "base_prefix": BASE_PREFIX,
            "sync_on_update": True,
        },
    }


def _read_version() -> str:
    """Odczytaj wersję z bdos/__init__.py."""
    init_file = BDOS_PKG / "__init__.py"
    if init_file.exists():
        for line in init_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("__version__"):
                return line.split("=")[1].strip().strip('"').strip("'")
    return "0.1.0"


# --- Fork mode ---

def is_fork_mode() -> bool:
    """Czy system działa w trybie fork (klient ma własne repo).

    Sprawdza config. Jeśli brak — sprawdza czy git remote 'upstream'
    wskazuje na oficjalne BDOS repo i naprawia config.
    """
    cfg = load_config()
    if cfg.get("fork", {}).get("enabled", False):
        return True

    # Fallback: upstream remote wskazujący na oficjalne BDOS = fork mode
    try:
        r = subprocess.run(
            ["git", "remote", "get-url", "upstream"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode == 0 and _is_upstream_url(r.stdout.strip()):
            cfg.setdefault("fork", {})["enabled"] = True
            save_config(cfg)
            return True
    except FileNotFoundError:
        pass

    return False


def _check_uncommitted_changes() -> list[str]:
    """Sprawdź niezacommitowane zmiany (staged + unstaged).

    Pomija:
    - Untracked pliki (??) — nie kolidują z merge
    - Pliki które updater sam modyfikuje (bdos_config.yaml, uv.lock, itp.)
    """
    _UPDATE_IGNORED = {
        "bdos_config.yaml",
        "uv.lock",
        "my/.last_update_sha",
        ".claude/settings.json",
    }
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if result.returncode != 0:
            return []
        changes = []
        for line in result.stdout.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            # Untracked pliki (??) nie blokują merge
            if line.startswith("??"):
                continue
            # Wyciągnij nazwę pliku (status to pierwsze 2 znaki + spacja)
            file_path = line[2:].strip().lstrip('"').rstrip('"')
            if file_path not in _UPDATE_IGNORED:
                changes.append(line)
        return changes
    except FileNotFoundError:
        return []


def _modify_gitignore_for_fork() -> bool:
    """Odkomentuj my/ i bdos_config.yaml w .gitignore (żeby fork mógł je commitować).

    Idempotentna — kolejne wywołania nie zmieniają pliku.

    Returns:
        True jeśli plik zmieniony, False jeśli bez zmian.
    """
    if not GITIGNORE_FILE.exists():
        return False

    content = GITIGNORE_FILE.read_text(encoding="utf-8")
    original = content

    # Komentuj linie "my/" i "bdos_config.yaml"
    new_lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if stripped == "my/":
            new_lines.append(f"# {line}  # uncommented by fork-init — fork tracks my/")
        elif stripped == "bdos_config.yaml":
            new_lines.append(f"# {line}  # uncommented by fork-init — fork tracks config")
        else:
            new_lines.append(line)

    new_content = "\n".join(new_lines)
    # Zachowaj trailing newline
    if content.endswith("\n") and not new_content.endswith("\n"):
        new_content += "\n"

    if new_content == original:
        return False

    GITIGNORE_FILE.write_text(new_content, encoding="utf-8")
    return True


def _is_upstream_url(url: str) -> bool:
    """Czy URL wskazuje na oficjalne repo BDOS (upstream)."""
    for org in UPSTREAM_ORGS:
        if org.lower() in url.lower():
            return True
    return False


def _get_remote_branch(remote: str = "upstream") -> str:
    """Wykryj główną gałąź remote (master lub main)."""
    try:
        # Spróbuj symbolic-ref
        result = subprocess.run(
            ["git", "symbolic-ref", f"refs/remotes/{remote}/HEAD"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if result.returncode == 0:
            ref = result.stdout.strip()
            # refs/remotes/<remote>/master → master
            return ref.split("/")[-1]
    except FileNotFoundError:
        pass

    # Fallback — sprawdź czy istnieje <remote>/master lub <remote>/main
    for branch in ("master", "main"):
        try:
            result = subprocess.run(
                ["git", "rev-parse", f"{remote}/{branch}"],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
            )
            if result.returncode == 0:
                return branch
        except FileNotFoundError:
            pass

    return "master"  # domyślnie


def _get_upstream_branch() -> str:
    """Wykryj główną gałąź upstream (master lub main)."""
    return _get_remote_branch("upstream")


def _has_credentials_in_files(files: list[str]) -> list[str]:
    """Sprawdź czy lista plików zawiera credentials/secret patterns."""
    suspicious = []
    for f in files:
        fname = f.lower().replace("\\", "/").split("/")[-1]
        for pattern in CREDENTIALS_PATTERNS:
            if pattern in fname:
                suspicious.append(f)
                break
    return suspicious


def _save_overwritten_changes(changes: list[dict]) -> Path:
    """Zapisz nadpisane zmiany klienta do my/.overwritten_changes.diff.

    Args:
        changes: lista dict z kluczami 'file' i 'diff'

    Returns:
        Ścieżka do zapisanego pliku.
    """
    MY_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Nadpisane zmiany klienta — {date.today().isoformat()}",
        "#",
        "# Te pliki w bdos/ miały Twoje zmiany, które zostały nadpisane przez upstream.",
        "# Claude Code może przeanalizować te diffy i zaproponować re-aplikację",
        "# na nowym kodzie. Zapytaj: 'przeanalizuj moje nadpisane zmiany'",
        "#",
        f"# Plików: {len(changes)}",
        "",
    ]
    for change in changes:
        lines.append(f"# === {change['file']} ===")
        lines.append(change.get("diff", "# (brak diffa)"))
        lines.append("")

    OVERWRITTEN_CHANGES_FILE.write_text("\n".join(lines), encoding="utf-8")
    return OVERWRITTEN_CHANGES_FILE


def _create_intents_from_overwritten(changes: list[dict]) -> int:
    """Twórz intenty z nadpisanych zmian klienta w fork mode.

    Zamiast zostawiać surowy diff w pliku, tworzy intenty z celem
    wyciągniętym z commit message klienta. Claude może je reimplementować
    na nowym kodzie upstream.

    Args:
        changes: lista dict z kluczami 'file' i 'diff'

    Returns:
        Liczba utworzonych intentów.
    """
    if not changes:
        return 0

    # Odczytaj istniejące intenty
    intents = []
    if INTENTS_FILE.exists():
        try:
            data = yaml.safe_load(INTENTS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                intents = data
        except Exception:
            pass

    created = 0
    today = date.today().isoformat()

    for change in changes:
        file_path = change["file"]
        diff = change.get("diff", "")

        # Wyciągnij cel z commit messages klienta dla tego pliku
        # --no-merges pomija merge commit, --first-parent śledzi branch klienta
        goal = ""
        try:
            r = subprocess.run(
                ["git", "log", "--oneline", "--no-merges", "--first-parent", "-3", "--", file_path],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
            )
            if r.returncode == 0 and r.stdout.strip():
                # Weź najnowszy commit message klienta (bez SHA)
                msgs = [line.split(" ", 1)[1] for line in r.stdout.strip().splitlines() if " " in line]
                goal = msgs[0] if msgs else ""
        except Exception:
            pass

        if not goal:
            goal = f"Zmiana klienta w {file_path} — nadpisana przez upstream"

        # Wyciągnij snippet kodu z diffa (linie dodane przez klienta)
        code_lines = []
        for line in diff.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                code_lines.append(line[1:])  # usuń prefix +
        code = "\n".join(code_lines[:80]) if code_lines else "(kod w diffie)"

        # Sprawdź czy intent dla tego pliku już istnieje — zaktualizuj
        found = False
        for intent in intents:
            if isinstance(intent, dict) and intent.get("file") == file_path:
                intent["goal"] = goal
                intent["code"] = code
                intent["date"] = today
                intent["source"] = "fork_update"
                found = True
                break

        if not found:
            intents.append({
                "file": file_path,
                "goal": goal,
                "where": "(nadpisane przez upstream — reimplementuj na nowym kodzie)",
                "code": code,
                "date": today,
                "source": "fork_update",
            })
        created += 1

    # Zapisz
    MY_DIR.mkdir(parents=True, exist_ok=True)
    with open(INTENTS_FILE, "w", encoding="utf-8") as f:
        yaml.dump(intents, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    return created


def get_overwritten_changes() -> list[str] | None:
    """Odczytaj listę nadpisanych plików z ostatniego fork update.

    Returns:
        Lista nazw plików lub None jeśli brak.
    """
    if not OVERWRITTEN_CHANGES_FILE.exists():
        return None
    try:
        content = OVERWRITTEN_CHANGES_FILE.read_text(encoding="utf-8")
        files = []
        for line in content.splitlines():
            if line.startswith("# === ") and line.endswith(" ==="):
                files.append(line[6:-4])
        return files if files else None
    except Exception:
        return None


def fork_init(fork_url: str) -> dict:
    """Inicjalizuj fork mode — ustaw remoty, .gitignore, config.

    Args:
        fork_url: URL repozytorium klienta (np. https://github.com/klient/my-bdos.git)

    Returns:
        dict z raportem (steps, warnings, errors)
    """
    report: dict = {
        "success": False,
        "steps": [],
        "warnings": [],
        "errors": [],
    }

    # 1. Walidacja — jesteśmy w git repo?
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode != 0:
            report["errors"].append("BDOS nie jest w repozytorium git. Uruchom najpierw: bdos install")
            return report
    except FileNotFoundError:
        report["errors"].append("Git nie jest zainstalowany. Zainstaluj git i spróbuj ponownie.")
        return report

    # 2. Walidacja — nie jesteśmy już w fork mode?
    if is_fork_mode():
        report["errors"].append("Własne repo jest już podłączone. Nie trzeba tego robić ponownie.")
        return report

    # 3. Walidacja URL
    if not fork_url or not fork_url.startswith(("https://", "git@")):
        report["errors"].append(f"Nieprawidłowy adres repozytorium: {fork_url}")
        return report

    # 3b. Sprawdź czy fork URL jest osiągalny
    try:
        r = subprocess.run(
            ["git", "ls-remote", fork_url],
            capture_output=True, text=True, cwd=PROJECT_ROOT, timeout=15,
        )
        if r.returncode != 0:
            stderr = r.stderr.strip()
            if "not found" in stderr.lower() or "does not exist" in stderr.lower():
                report["errors"].append(
                    f"Repozytorium nie istnieje: {fork_url}. "
                    "Sprawdź URL i upewnij się, że repo jest już stworzone na GitHubie."
                )
            elif "permission" in stderr.lower() or "denied" in stderr.lower():
                report["errors"].append(
                    f"Brak dostępu do repozytorium: {fork_url}. "
                    "Sprawdź uprawnienia (gh auth status) i spróbuj ponownie."
                )
            else:
                report["errors"].append(
                    f"Nie udało się połączyć z repozytorium: {fork_url}. "
                    f"Szczegóły: {stderr[:200]}"
                )
            return report
    except subprocess.TimeoutExpired:
        report["warnings"].append(
            "Nie udało się zweryfikować dostępności repozytorium (timeout). "
            "Kontynuuję — jeśli push nie zadziała, sprawdź URL i połączenie."
        )
    except FileNotFoundError:
        pass  # git nie znalezione — złapane wcześniej

    # 4. Sprawdź istniejące remoty i ustaw upstream + origin
    r = subprocess.run(
        ["git", "remote", "-v"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    remotes_output = r.stdout.strip() if r.returncode == 0 else ""

    # Parsuj remoty: {name: url}
    remotes: dict[str, str] = {}
    for line in remotes_output.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            remotes[parts[0]] = parts[1]

    # Szukaj remote wskazujący na BDOS upstream
    upstream_set = False
    for name, url in remotes.items():
        if _is_upstream_url(url):
            if name != "upstream":
                # Rename na upstream
                r = subprocess.run(
                    ["git", "remote", "rename", name, "upstream"],
                    capture_output=True, text=True, cwd=PROJECT_ROOT,
                )
                if r.returncode != 0:
                    report["errors"].append(f"git remote rename {name} upstream failed: {r.stderr.strip()}")
                    return report
                report["steps"].append(f"Remote '{name}' → 'upstream' ({url})")
            else:
                report["steps"].append(f"Remote 'upstream' już istnieje ({url})")
            upstream_set = True
            break

    if not upstream_set:
        # Dodaj upstream ręcznie z domyślnym URL
        cfg = load_config()
        upstream_url = cfg.get("upstream_url", "https://github.com/liveads-pl/BDOS-AI.git")
        r = subprocess.run(
            ["git", "remote", "add", "upstream", upstream_url],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode != 0:
            report["errors"].append(f"git remote add upstream failed: {r.stderr.strip()}")
            return report
        report["steps"].append(f"Dodano remote 'upstream' → {upstream_url}")

    # Ustaw origin → fork klienta
    if "origin" in remotes:
        # Jeśli origin wskazuje na upstream — zamień na fork
        if _is_upstream_url(remotes.get("origin", "")):
            r = subprocess.run(
                ["git", "remote", "set-url", "origin", fork_url],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
            )
            if r.returncode != 0:
                report["errors"].append(f"git remote set-url origin failed: {r.stderr.strip()}")
                return report
            report["steps"].append(f"Remote 'origin' zmieniony → {fork_url}")
        elif remotes.get("origin") == fork_url:
            report["steps"].append(f"Remote 'origin' już wskazuje na {fork_url}")
        else:
            r = subprocess.run(
                ["git", "remote", "set-url", "origin", fork_url],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
            )
            if r.returncode != 0:
                report["errors"].append(f"git remote set-url origin failed: {r.stderr.strip()}")
                return report
            report["steps"].append(f"Remote 'origin' zmieniony → {fork_url}")
    else:
        r = subprocess.run(
            ["git", "remote", "add", "origin", fork_url],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode != 0:
            report["errors"].append(f"git remote add origin failed: {r.stderr.strip()}")
            return report
        report["steps"].append(f"Dodano remote 'origin' → {fork_url}")

    # 5. .gitignore — odkomentuj my/ i bdos_config.yaml
    if _modify_gitignore_for_fork():
        report["steps"].append(".gitignore: my/ i bdos_config.yaml odkomentowane (fork je śledzi)")
    else:
        report["steps"].append(".gitignore: już skonfigurowany dla forka")

    # 6. Upewnij się że credentials safety net jest w .gitignore
    gitignore_content = GITIGNORE_FILE.read_text(encoding="utf-8") if GITIGNORE_FILE.exists() else ""
    if "**/credentials*" not in gitignore_content:
        with open(GITIGNORE_FILE, "a", encoding="utf-8") as f:
            f.write("\n# Safety net — fork mode\n**/credentials*\n")
        report["steps"].append(".gitignore: dodano safety net **/credentials*")

    # 7. Config — zapisz fork settings
    cfg = load_config()
    cfg["fork"] = {
        "enabled": True,
        "origin_url": fork_url,
        "initialized_at": date.today().isoformat(),
    }
    save_config(cfg)
    report["steps"].append("Config: fork mode aktywny")

    # 8. Upewnij się że my/ istnieje
    created = create_my_skeleton()
    if created:
        report["steps"].append("Utworzono katalog my/ ze szkieletem")

    # 9. Ostrzeżenie o credentials
    report["warnings"].append(
        "NIGDY nie commituj pliku credentials.yaml ani tokenów. "
        "Credentials są w ~/.bdos/ (poza repo) — tam powinny zostać."
    )

    report["success"] = True
    return report


def fork_update() -> dict:
    """Update w fork mode: fetch upstream → merge → resolve conflicts → regenerate.

    Returns:
        dict z raportem (merge_status, conflicts, files_changed, etc.)
    """
    report: dict = {
        "success": False,
        "merge_status": None,
        "conflicts_resolved": [],
        "client_changes_overwritten": [],
        "files_changed": [],
        "pip_install": None,
        "regenerate": None,
        "tests": None,
        "sha_before": None,
        "sha_after": None,
    }

    # 0. Ustaw pull.rebase false (idempotentne — bezpieczne do wielokrotnego wywołania)
    subprocess.run(
        ["git", "config", "pull.rebase", "false"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )

    # 0.5 Sprawdź na jakim branchu jest klient
    r = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    current_branch = r.stdout.strip() if r.returncode == 0 else None
    if current_branch and current_branch not in ("master", "main"):
        report["merge_status"] = "wrong_branch"
        report["errors"] = [
            f"Aktualizacja działa tylko na głównej gałęzi (master), "
            f"a Ty jesteś na '{current_branch}'."
        ]
        return report

    # 1. Blokuj na uncommitted changes
    # settings.json jest generowany — nie powinien blokować update
    if (PROJECT_ROOT / ".claude" / "settings.json").exists():
        subprocess.run(
            ["git", "checkout", ".claude/settings.json"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
    # .last_update_sha — auto-untrack jeśli klient go commitnął (teraz w .gitignore)
    r_untrack = subprocess.run(
        ["git", "rm", "--cached", "my/.last_update_sha"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    if r_untrack.returncode == 0:
        # Commituj untrack żeby nie blokował _check_uncommitted_changes
        subprocess.run(
            ["git", "commit", "-m", "Untrack my/.last_update_sha (now in .gitignore)"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
    uncommitted = _check_uncommitted_changes()
    if uncommitted:
        report["uncommitted_block"] = uncommitted
        report["merge_status"] = "blocked"
        return report

    # 2. Sprawdź czy nie ma credentials w staged
    staged_result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    if staged_result.returncode == 0:
        suspicious = _has_credentials_in_files(staged_result.stdout.strip().splitlines())
        if suspicious:
            report["merge_status"] = "blocked_credentials"
            report["errors"] = [
                f"STOP: wykryto pliki z danymi logowania: {', '.join(suspicious)}. "
                "Te pliki NIE powinny być w repozytorium. "
                "Napisz do Claude'a: 'mam credentials w git, pomóż usunąć'"
            ]
            return report

    # 3. Backup
    report["backup"] = backup()

    # 4. SHA before
    report["sha_before"] = _get_head_sha()

    # 5. Fetch upstream
    r = subprocess.run(
        ["git", "fetch", "upstream"],
        capture_output=True, text=True, cwd=PROJECT_ROOT, timeout=30,
    )
    if r.returncode != 0:
        report["merge_status"] = "fetch_failed"
        report["errors"] = [
            "Nie udało się połączyć z serwerem BDOS. "
            "Sprawdź połączenie z internetem i spróbuj ponownie."
        ]
        return report

    # 6. Wykryj branch upstream
    upstream_branch = _get_upstream_branch()

    # 7. Sprawdź co się zmieniło
    r = subprocess.run(
        ["git", "diff", "--name-only", f"HEAD...upstream/{upstream_branch}"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    if r.returncode == 0:
        report["files_changed"] = [f for f in r.stdout.strip().splitlines() if f.strip()]

    if not report["files_changed"]:
        report["merge_status"] = "up_to_date"
        report["success"] = True
        # Regenerate mimo braku zmian — mogły być ściągnięte ręcznie
        try:
            regenerate_claude_md()
            regenerate_settings()
            sync_skills_and_commands()
            report["regenerate"] = "OK"
        except Exception:
            pass
        return report

    # 8. Merge
    r = subprocess.run(
        ["git", "merge", f"upstream/{upstream_branch}", "--no-edit"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )

    if r.returncode == 0:
        # Clean merge
        report["merge_status"] = "clean"
    else:
        # Konflikty — resolve
        report["merge_status"] = "conflicts"

        # Znajdź pliki z konfliktem
        r_status = subprocess.run(
            ["git", "diff", "--name-only", "--diff-filter=U"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        conflict_files = r_status.stdout.strip().splitlines() if r_status.returncode == 0 else []

        for cf in conflict_files:
            cf = cf.strip()
            if not cf:
                continue

            if cf.startswith("bdos/") or cf in ("pyproject.toml", ".claude/settings.json", "uv.lock", ".python-version", ".gitignore"):
                # Upstream wygrywa dla core
                # Zachowaj pełny diff klienta vs upstream w raporcie
                try:
                    client_diff = subprocess.run(
                        ["git", "diff", f"upstream/{upstream_branch}...HEAD", "--", cf],
                        capture_output=True, text=True, cwd=PROJECT_ROOT,
                    )
                    if client_diff.returncode == 0 and client_diff.stdout.strip():
                        report["client_changes_overwritten"].append({
                            "file": cf,
                            "diff": client_diff.stdout,
                        })
                except Exception:
                    pass

                subprocess.run(
                    ["git", "checkout", "--theirs", cf],
                    capture_output=True, text=True, cwd=PROJECT_ROOT,
                )
                subprocess.run(
                    ["git", "add", cf],
                    capture_output=True, text=True, cwd=PROJECT_ROOT,
                )
                report["conflicts_resolved"].append(cf)
            else:
                # Pliki użytkownika (my/, .gitignore, etc.) — klient wygrywa
                subprocess.run(
                    ["git", "checkout", "--ours", cf],
                    capture_output=True, text=True, cwd=PROJECT_ROOT,
                )
                subprocess.run(
                    ["git", "add", cf],
                    capture_output=True, text=True, cwd=PROJECT_ROOT,
                )

        # .gitignore: upstream wygrywa ale przywróć fork-specific zmiany
        if ".gitignore" in conflict_files:
            _modify_gitignore_for_fork()
            subprocess.run(
                ["git", "add", ".gitignore"],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
            )

        # Commit merge resolution
        r_commit = subprocess.run(
            ["git", "commit", "--no-edit"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r_commit.returncode != 0:
            report["merge_status"] = "commit_failed"
            report["errors"] = [
                "Aktualizacja nie mogła się zakończyć — są nierozwiązane konflikty. "
                "Napisz do Claude'a: 'pomóż dokończyć aktualizację'"
            ]
            return report

    # 8.5 Nadpisane zmiany klienta → intenty (do reimplementacji przez Claude)
    if report["client_changes_overwritten"]:
        _save_overwritten_changes(report["client_changes_overwritten"])
        n = _create_intents_from_overwritten(report["client_changes_overwritten"])
        if n:
            report["intents_created"] = n
    elif OVERWRITTEN_CHANGES_FILE.exists():
        # Czyste merge — usuń stary plik jeśli istnieje
        OVERWRITTEN_CHANGES_FILE.unlink()

    # 9. Instalacja zależności — uv sync (gdy .venv + uv) lub pip install (legacy)
    venv_path = PROJECT_ROOT / ".venv"
    uv_ok = False
    uv_bin = _find_uv() if venv_path.exists() else None
    if uv_bin:
        r = subprocess.run(
            [uv_bin, "sync", "--all-extras"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode == 0:
            report["pip_install"] = "OK (uv sync)"
        else:
            report["pip_install"] = f"Błąd uv sync: {r.stderr.strip()[:200]}"
        uv_ok = True

    if not uv_ok:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-e", ".[all]", "--quiet"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        report["pip_install"] = "OK" if r.returncode == 0 else f"Błąd: {r.stderr.strip()[:200]}"

    # 10. Regenerate
    regenerate_claude_md()
    regenerate_settings()
    sync_skills_and_commands()
    report["regenerate"] = "OK"

    # 11. SHA after
    report["sha_after"] = _get_head_sha()
    if report["sha_before"] or report["sha_after"]:
        save_update_sha(report["sha_before"], report["sha_after"])

    # 12. Config update
    cfg = load_config()
    cfg["version"] = _read_version()
    cfg["updated_at"] = date.today().isoformat()
    save_config(cfg)

    # 13. Testy (tylko dla developerów — fork mode to klienci)
    cfg_dev = load_config()
    if cfg_dev.get("developer"):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", "tests/", "-q", "--tb=short"],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
                timeout=120,
            )
            if r.returncode == 0:
                report["tests"] = "OK"
            else:
                report["tests"] = f"Błędy: {r.stdout.strip()[-300:]}"
        except (subprocess.TimeoutExpired, FileNotFoundError):
            report["tests"] = "pominięte"

    report["success"] = True
    return report


# --- Intenty — śledzenie zmian w core ---

def _get_head_sha() -> str | None:
    """Pobierz aktualny SHA HEAD z gita. None jeśli błąd."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None
    except FileNotFoundError:
        return None


def save_update_sha(before: str | None, after: str | None) -> None:
    """Zapisz SHA sprzed i po update do my/.last_update_sha."""
    MY_DIR.mkdir(parents=True, exist_ok=True)
    lines = []
    if before:
        lines.append(f"before={before}")
    if after:
        lines.append(f"after={after}")
    UPDATE_SHA_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _read_update_sha() -> tuple[str | None, str | None]:
    """Odczytaj before/after SHA z my/.last_update_sha."""
    if not UPDATE_SHA_FILE.exists():
        return None, None
    before = None
    after = None
    for line in UPDATE_SHA_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("before="):
            before = line[7:]
        elif line.startswith("after="):
            after = line[6:]
    return before, after


def _read_intents() -> list[dict]:
    """Odczytaj intenty z my/intents.yaml. Pusta lista jeśli brak."""
    if not INTENTS_FILE.exists():
        return []
    try:
        data = yaml.safe_load(INTENTS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return []


def get_pending_intents() -> list[dict]:
    """Zwróć WSZYSTKIE intenty po aktualizacji z weryfikacją czy już w kodzie.

    Intent aktywuje się raz — przy pierwszym update po zapisaniu.
    Jeśli kod z intentu już jest w aktualnym pliku (np. deweloper wdrożył
    tę samą zmianę) → intent dostaje status "already_in_code".

    Returns:
        Lista intentów z my/intents.yaml (z opcjonalnym status).
        Pusta lista jeśli brak intentów lub nie było update'u.
    """
    before, after = _read_update_sha()
    if not before or not after or before == after:
        return []

    intents = _read_intents()

    for intent in intents:
        filepath = PROJECT_ROOT / intent.get("file", "")
        code_snippet = intent.get("code", "")
        if filepath.exists() and code_snippet:
            try:
                content = filepath.read_text(encoding="utf-8")
                key_lines = [
                    l.strip() for l in code_snippet.splitlines()
                    if l.strip() and not l.strip().startswith("#")
                ]
                if key_lines:
                    matches = sum(1 for l in key_lines if l in content)
                    if matches >= len(key_lines) * 0.7:
                        intent["status"] = "already_in_code"
            except Exception:
                pass

    return intents


# --- Regeneracja CLAUDE.md ---

def regenerate_claude_md() -> str:
    """Generuj CLAUDE.md z szablonu + my/CLAUDE.md.

    Returns:
        Ścieżka do wygenerowanego pliku.
    """
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Brak szablonu: {TEMPLATE_FILE}")

    template = TEMPLATE_FILE.read_text(encoding="utf-8")

    # --- CLAUDE.md użytkownika ---
    user_claude = ""
    user_claude_file = MY_DIR / "CLAUDE.md"
    if user_claude_file.exists():
        content = user_claude_file.read_text(encoding="utf-8").strip()
        if content:
            user_claude = content

    # --- Złóż finalny plik ---
    header = (
        "<!-- TEN PLIK JEST GENEROWANY AUTOMATYCZNIE.\n"
        "     Nie edytuj ręcznie — Twoje zmiany zostaną nadpisane.\n"
        "     Edytuj: my/CLAUDE.md (dodatkowe instrukcje)\n"
        "     Potem: bdos update --regenerate\n"
        "-->\n\n"
    )

    result = header + template

    # Wstaw CLAUDE.md użytkownika
    if user_claude:
        result = result.replace("<!-- CLAUDE_USER -->", user_claude)
    else:
        result = result.replace(
            "<!-- CLAUDE_USER -->",
            "_Brak dodatkowych instrukcji. Edytuj my/CLAUDE.md i uruchom: bdos update --regenerate_",
        )

    CLAUDE_MD.write_text(result, encoding="utf-8")
    return str(CLAUDE_MD)


# --- Sprawdzanie aktualności ---

def check_stale_files() -> bool:
    """Sprawdź czy pliki w my/ są nowsze niż wygenerowany CLAUDE.md.

    Returns:
        True jeśli CLAUDE.md jest nieaktualny (pliki w my/ nowsze).
    """
    if not CLAUDE_MD.exists() or not MY_DIR.exists():
        return False

    claude_mtime = CLAUDE_MD.stat().st_mtime

    # Sprawdź my/CLAUDE.md
    user_claude = MY_DIR / "CLAUDE.md"
    if user_claude.exists() and user_claude.stat().st_mtime > claude_mtime:
        return True

    # Sprawdź my/commands/*.md
    commands_dir = MY_DIR / "commands"
    if commands_dir.exists():
        for f in commands_dir.glob("*.md"):
            if f.name.lower() != "readme.md" and f.stat().st_mtime > claude_mtime:
                return True

    # Sprawdź my/skills/*/SKILL.md
    skills_dir = MY_DIR / "skills"
    if skills_dir.exists():
        for d in skills_dir.iterdir():
            if d.is_dir():
                skill_file = d / "SKILL.md"
                if skill_file.exists() and skill_file.stat().st_mtime > claude_mtime:
                    return True

    return False


def list_all_skills_and_commands() -> dict:
    """Listuj wszystkie dostępne skille i komendy.

    Returns:
        dict z kluczami: base_skills, user_skills, user_commands
        Każdy element: list of (name, description)
    """
    result: dict = {"base_skills": [], "user_skills": [], "user_commands": []}

    # Bazowe skille (.claude/skills/bdos-*)
    if SKILLS_DIR.exists():
        for d in sorted(SKILLS_DIR.iterdir()):
            if d.is_dir() and d.name.startswith(BASE_PREFIX):
                desc = _extract_skill_description(d / "SKILL.md")
                result["base_skills"].append((d.name, desc))

    # User skille (.claude/skills/ bez bdos-*)
    if SKILLS_DIR.exists():
        for d in sorted(SKILLS_DIR.iterdir()):
            if d.is_dir() and not d.name.startswith(BASE_PREFIX):
                desc = _extract_skill_description(d / "SKILL.md")
                result["user_skills"].append((d.name, desc))

    # User komendy (.claude/commands/ bez bdos-*)
    if COMMANDS_DIR.exists():
        for f in sorted(COMMANDS_DIR.glob("*.md")):
            if not f.name.startswith(BASE_PREFIX):
                desc = _extract_command_description(f)
                result["user_commands"].append((f.stem, desc))

    return result


def _extract_skill_description(path: Path) -> str:
    """Wyciągnij opis z YAML frontmatter SKILL.md."""
    if not path.exists():
        return ""
    try:
        text = path.read_text(encoding="utf-8")
        if text.startswith("---"):
            end = text.find("---", 3)
            if end > 0:
                frontmatter = yaml.safe_load(text[3:end])
                if isinstance(frontmatter, dict):
                    return frontmatter.get("description", "")
        # Fallback: pierwsza niepusta linia po frontmatter
        for line in text.splitlines():
            line = line.strip()
            if line and not line.startswith("---") and not line.startswith("#"):
                return line[:80]
    except Exception:
        pass
    return ""


def _extract_command_description(path: Path) -> str:
    """Wyciągnij opis z pierwszej linii pliku komendy."""
    if not path.exists():
        return ""
    try:
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line[:80]
    except Exception:
        pass
    return ""


# --- Regeneracja .claude/settings.json ---


def _python_cmd(module: str) -> str:
    """Komenda do uruchomienia modułu Pythona.

    Generuje shell wrapper który:
    1. Sprawdza .venv/bin/python (uv install) — jeśli istnieje, użyj go
    2. Fallback: Homebrew PATH + szukanie python3, python3.13, python3.12, python
    3. Weryfikacja wersji >= 3.12 (pomija systemowe 3.9 na macOS)
    4. Jeśli żaden nie działa → exit 0 (cichy skip, nie hook error)

    Obsługuje oba tryby: uv (.venv) i legacy (pip install systemowy).
    """
    return (
        # Priorytet: .venv z uv (zawsze ma wszystkie paczki)
        # macOS: .venv/bin/python | Windows (Git Bash): .venv/Scripts/python
        f'if [ -x .venv/bin/python ]; then PY=.venv/bin/python; '
        f'elif [ -x .venv/Scripts/python ]; then PY=.venv/Scripts/python; else '
        # Fallback: macOS Homebrew nie jest w PATH w czystym bashu
        f'[ -d /opt/homebrew/bin ] && export PATH="/opt/homebrew/bin:$PATH"; '
        f'[ -d /usr/local/bin ] && export PATH="/usr/local/bin:$PATH"; '
        f'PY=""; for p in python3 python3.13 python3.12 python; do '
        f"$p -c 'import sys; sys.exit(0 if sys.version_info>=(3,12) else 1)' "
        f"2>/dev/null && PY=$p && break; done; "
        f"fi; "
        f'[ -z "$PY" ] && exit 0; '
        f"$PY -m {module}"
    )


def _build_hooks() -> dict:
    """Zbuduj hooki BDOS."""
    return {
        "hooks": {
            "SessionStart": [
                {
                    "matcher": "",
                    "hooks": [
                        {
                            "type": "command",
                            "command": _python_cmd("bdos.startup"),
                        },
                    ],
                }
            ],
            "PreToolUse": [
                {
                    "matcher": "Bash",
                    "hooks": [
                        {
                            "type": "command",
                            "command": _python_cmd("bdos.pre_tool_guard"),
                        }
                    ],
                },
            ],
            "PostToolUse": [
                {
                    "matcher": "Edit|Write",
                    "hooks": [
                        {
                            "type": "command",
                            "command": _python_cmd("bdos.intent_check"),
                        }
                    ],
                },
            ],
            "UserPromptSubmit": [
                {
                    "matcher": "",
                    "hooks": [
                        {
                            "type": "command",
                            "command": _python_cmd("bdos.intent_remind"),
                        }
                    ],
                }
            ],
        }
    }


def _build_status_line() -> dict:
    """Zbuduj statusLine z pełną ścieżką do interpretera."""
    return {
        "type": "command",
        "command": _python_cmd("bdos.statusline"),
    }


SETTINGS_LOCAL_FILE = SETTINGS_FILE.parent / "settings.local.json"

_LOCAL_KEYS = ("permissions", "allowedTools")


def _migrate_permissions_to_local(source: dict) -> None:
    """Przenieś permissions/allowedTools z settings.json do settings.local.json.

    Claude Code może zapisać "always allow" do settings.json zamiast .local
    (znany bug). Regenerator wywołuje to PRZED czyszczeniem settings.json,
    żeby użytkownik nie stracił swoich uprawnień.
    """
    to_migrate = {k: source[k] for k in _LOCAL_KEYS if k in source}
    if not to_migrate:
        return

    local: dict = {}
    if SETTINGS_LOCAL_FILE.exists():
        try:
            local = json.loads(SETTINGS_LOCAL_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            local = {}

    # Merguj — istniejące wpisy w .local mają priorytet
    for key, value in to_migrate.items():
        if key not in local:
            local[key] = value
        elif key == "permissions":
            # Dołącz nowe allow/deny do istniejących (bez duplikatów)
            for section in ("allow", "deny"):
                existing_rules = set(local.get(key, {}).get(section, []))
                for rule in value.get(section, []):
                    if rule not in existing_rules:
                        local.setdefault(key, {}).setdefault(section, []).append(rule)
        elif key == "allowedTools":
            existing_tools = set(local.get(key, []))
            for tool in value:
                if tool not in existing_tools:
                    local.setdefault(key, []).append(tool)

    SETTINGS_LOCAL_FILE.write_text(
        json.dumps(local, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"  Migracja permissions: {', '.join(to_migrate.keys())} "
        f"→ settings.local.json"
    )


def regenerate_settings() -> str:
    """Generuj .claude/settings.json z hookami BDOS.

    Buduje plik od zera — TYLKO systemowe klucze (hooks, statusLine).
    Lokalne ustawienia (permissions, allowedTools) NIE trafiają tu —
    żyją w settings.local.json (w .gitignore).

    Hooki użytkownika (nie-BDOS) są zachowywane z istniejącego pliku.

    Returns:
        Ścieżka do wygenerowanego pliku.
    """
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)

    existing: dict = {}
    if SETTINGS_FILE.exists():
        try:
            existing = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            existing = {}

    # Auto-migracja: jeśli settings.json ma permissions/allowedTools,
    # przenieś je do settings.local.json (bug w Claude Code może je tu zapisać).
    _migrate_permissions_to_local(existing)

    # Merge hooks — zachowaj hooki użytkownika, dodaj/aktualizuj hooki BDOS
    bdos_hooks = _build_hooks()["hooks"]
    existing_hooks = existing.get("hooks", {})

    def _is_bdos_hook(entry: dict) -> bool:
        for h in entry.get("hooks", []):
            cmd = h.get("command", "")
            if "bdos." in cmd:
                return True
        return False

    for event, bdos_entries in bdos_hooks.items():
        current = existing_hooks.get(event, [])
        user_entries = [e for e in current if not _is_bdos_hook(e)]
        existing_hooks[event] = bdos_entries + user_entries

    # Podmień TYLKO klucze BDOS — reszta (mcpServers, inne) zostaje nietknięta.
    # permissions/allowedTools celowo usunięte (settings.local.json).
    existing.pop("permissions", None)
    existing.pop("allowedTools", None)
    existing["hooks"] = existing_hooks
    existing["statusLine"] = _build_status_line()
    clean = existing

    SETTINGS_FILE.write_text(
        json.dumps(clean, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Bazowy settings.local.json — TYLKO gdy nie istnieje.
    # Nigdy nie nadpisuj — użytkownik mógł dodać własne permissions/allow.
    if not SETTINGS_LOCAL_FILE.exists():
        base_local = {
            "permissions": {
                "deny": [
                    "Read(~/.bdos/credentials.yaml)",
                ],
            },
        }
        SETTINGS_LOCAL_FILE.write_text(
            json.dumps(base_local, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return str(SETTINGS_FILE)


# --- Sync skilli i komend ---

def sync_commands() -> dict:
    """Synchronizuj skille i komendy. Wrapper na sync_skills_and_commands()."""
    return sync_skills_and_commands()


def sync_skills_and_commands() -> dict:
    """Synchronizuj skille (auto-wywoływane) i komendy (ręczne).

    Skille: bdos/data/claude/skills/ → .claude/skills/ (bazowe)
            my/skills/ → .claude/skills/ (user)
    Komendy: bdos/data/claude/commands/ → .claude/commands/ (bazowe, legacy)
             my/commands/ → .claude/commands/ (user)

    Returns:
        dict z kluczami: base_skills, user_skills, base_commands, user_commands
    """
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    COMMANDS_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "base_skills": [], "user_skills": [],
        "base_commands": [], "user_commands": [],
    }

    # --- Skille ---

    # 1. Usuń stare bazowe skille (bdos-*)
    for d in SKILLS_DIR.iterdir():
        if d.is_dir() and d.name.startswith(BASE_PREFIX):
            shutil.rmtree(d)

    # 2. Kopiuj bazowe skille z szablonu
    if TEMPLATE_SKILLS.exists():
        for d in TEMPLATE_SKILLS.iterdir():
            if d.is_dir() and d.name.startswith(BASE_PREFIX):
                dest = SKILLS_DIR / d.name
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(d, dest)
                report["base_skills"].append(d.name)

    # 3. Kopiuj skille użytkownika (pomijaj bdos-*)
    user_skills = MY_DIR / "skills"
    if user_skills.exists():
        for d in user_skills.iterdir():
            if not d.is_dir() or d.name.lower() == "readme.md":
                continue
            if d.name.startswith(BASE_PREFIX):
                continue
            skill_file = d / "SKILL.md"
            if not skill_file.exists():
                continue
            dest = SKILLS_DIR / d.name
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(d, dest)
            report["user_skills"].append(d.name)

    # --- Komendy (legacy, nadal obsługiwane) ---

    # 4. Wyczyść .claude/commands/ (bazowe bdos-* + stare user)
    for f in COMMANDS_DIR.glob("*.md"):
        f.unlink()

    # 5. Kopiuj bazowe komendy z szablonu (jeśli istnieją)
    if TEMPLATE_COMMANDS.exists():
        for f in TEMPLATE_COMMANDS.glob(f"{BASE_PREFIX}*.md"):
            dest = COMMANDS_DIR / f.name
            shutil.copy2(f, dest)
            report["base_commands"].append(f.name)

    # 6. Kopiuj komendy użytkownika (pomijaj bdos-*)
    user_commands = MY_DIR / "commands"
    if user_commands.exists():
        for f in user_commands.glob("*.md"):
            if f.name.lower() == "readme.md":
                continue
            if f.name.startswith(BASE_PREFIX):
                continue
            dest = COMMANDS_DIR / f.name
            shutil.copy2(f, dest)
            report["user_commands"].append(f.name)

    # 7. Regeneruj .claude/settings.json (hooki BDOS)
    regenerate_settings()

    return report


# --- Szkielet my/ ---

def create_my_skeleton() -> bool:
    """Utwórz katalog my/ ze szkieletem (jeśli nie istnieje).

    Returns:
        True jeśli utworzono, False jeśli już istniał.
    """
    if MY_DIR.exists():
        # Upewnij się że podkatalogi istnieją
        for sub in ["commands", "skills", "extensions", "integrations"]:
            (MY_DIR / sub).mkdir(exist_ok=True)
        # __init__.py żeby my/ i my/integrations/ były importowalne
        for init in [MY_DIR / "__init__.py", MY_DIR / "integrations" / "__init__.py"]:
            if not init.exists():
                init.write_text("", encoding="utf-8")
        return False

    MY_DIR.mkdir()

    # commands/
    commands_dir = MY_DIR / "commands"
    commands_dir.mkdir()
    (commands_dir / "README.md").write_text(
        "# Komendy użytkownika\n\n"
        "Wrzuć tu pliki `.md` z własnymi komendami dla Claude Code.\n\n"
        "Przykłady:\n"
        "- `weekly-report.md` — Twój cotygodniowy raport\n"
        "- `client-brief.md` — briefing dla nowego klienta\n"
        "- `audit-checklist.md` — lista kontrolna audytu\n\n"
        "Komendy będą dostępne w Claude Code jako `/nazwa-pliku`.\n\n"
        "**Uwaga**: Nie używaj prefixu `bdos-` — jest zarezerwowany dla bazowych komend systemu.\n\n"
        "Po dodaniu komendy uruchom: `bdos update --regenerate`\n",
        encoding="utf-8",
    )

    # skills/
    skills_dir = MY_DIR / "skills"
    skills_dir.mkdir()
    (skills_dir / "README.md").write_text(
        "# Skille użytkownika\n\n"
        "Twórz tu foldery ze SKILL.md — Claude Code automatycznie je wykryje i będzie używać.\n\n"
        "## Jak stworzyć skill\n\n"
        "1. Utwórz folder z nazwą skilla, np. `my/skills/weekly-report/`\n"
        "2. W folderze utwórz `SKILL.md` z nagłówkiem YAML:\n\n"
        "```yaml\n"
        "---\n"
        "description: Use when user asks for a weekly performance report\n"
        "---\n\n"
        "Tu instrukcje dla Claude co ma robić...\n"
        "```\n\n"
        "3. Uruchom: `bdos update --regenerate`\n\n"
        "## Ważne\n\n"
        "- `description` pisz po angielsku — Claude Code tego wymaga do auto-wykrywania\n"
        "- Treść skilla (pod nagłówkiem YAML) może być po polsku\n"
        "- **Nie używaj prefixu `bdos-`** — zarezerwowany dla bazowych skilli systemu\n",
        encoding="utf-8",
    )

    # extensions/
    extensions_dir = MY_DIR / "extensions"
    extensions_dir.mkdir()
    (extensions_dir / "README.md").write_text(
        "# Rozszerzenia użytkownika\n\n"
        "Miejsce na Twoje moduły Python.\n\n"
        "Pliki `.py` tutaj możesz importować w ad-hoc skryptach:\n"
        "```python\n"
        "from my.extensions import moj_modul\n"
        "```\n\n"
        "Folder na przyszłość — na razie brak automatycznego ładowania.\n",
        encoding="utf-8",
    )

    # integrations/
    integrations_dir = MY_DIR / "integrations"
    integrations_dir.mkdir()
    (integrations_dir / "__init__.py").write_text("", encoding="utf-8")
    (integrations_dir / "README.md").write_text(
        "# Integracje użytkownika\n\n"
        "Miejsce na Twoje integracje z zewnętrznymi API (Merchant Center, MCP, inne).\n\n"
        "## Jak dodać integrację\n\n"
        "1. Utwórz plik `.py` w tym katalogu, np. `merchant_center.py`\n"
        "2. Importuj w skillach lub skryptach:\n\n"
        "```python\n"
        "from my.integrations.merchant_center import get_products\n"
        "```\n\n"
        "3. Stwórz skill do integracji: `my/skills/merchant-center/SKILL.md`\n\n"
        "## Dlaczego tu, nie w `bdos/integrations/`?\n\n"
        "`bdos/integrations/` to core systemu — nadpisywane przy aktualizacji.\n"
        "Pliki w `my/integrations/` przeżywają każdy update i są wersjonowane w fork mode.\n",
        encoding="utf-8",
    )

    # CLAUDE.md — starter
    (MY_DIR / "CLAUDE.md").write_text(
        "# Moje instrukcje dla Claude\n\n"
        "<!-- Wpisz tu dodatkowe instrukcje, które Claude ma uwzględniać.\n"
        "     Ten plik NIGDY nie jest nadpisywany przez aktualizacje.\n"
        "     Po edycji uruchom: bdos update --regenerate -->\n\n"
        "## Moje preferencje\n\n"
        "<!-- Przykłady:\n"
        "- Zawsze pokazuj dane w PLN\n"
        "- Przy analizie kampanii skupiaj się na ROAS\n"
        "- Nie proponuj zmian budżetów bez mojej zgody\n"
        "-->\n",
        encoding="utf-8",
    )

    return True


# --- Backup / Rollback ---

MAX_BACKUPS = 3


def _rotate_backups() -> None:
    """Usuń najstarsze backupy, zachowaj MAX_BACKUPS - 1 (robimy miejsce na nowy)."""
    if not BACKUP_DIR.exists():
        return
    # Foldery z datami sortują się naturalnie (YYYY-MM-DD_HH-MM)
    dirs = sorted(
        [d for d in BACKUP_DIR.iterdir() if d.is_dir()],
        key=lambda d: d.name,
    )
    # Zostaw MAX_BACKUPS - 1 (zaraz dodamy nowy)
    while len(dirs) >= MAX_BACKUPS:
        shutil.rmtree(dirs.pop(0))


def backup() -> str:
    """Backup core do _backup/<data>/. Rotacja — max 3 ostatnie. Zwraca ścieżkę."""
    BACKUP_DIR.mkdir(exist_ok=True)
    _rotate_backups()

    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    target = BACKUP_DIR / stamp
    target.mkdir(exist_ok=True)

    # bdos/
    shutil.copytree(BDOS_PKG, target / "bdos")
    # pyproject.toml
    pyproject = PROJECT_ROOT / "pyproject.toml"
    if pyproject.exists():
        shutil.copy2(pyproject, target / "pyproject.toml")
    # CLAUDE.md
    if CLAUDE_MD.exists():
        shutil.copy2(CLAUDE_MD, target / "CLAUDE.md")

    return str(target)


def _latest_backup() -> Path | None:
    """Znajdź najnowszy backup (ostatni folder w _backup/)."""
    if not BACKUP_DIR.exists():
        return None
    dirs = sorted(
        [d for d in BACKUP_DIR.iterdir() if d.is_dir()],
        key=lambda d: d.name,
    )
    return dirs[-1] if dirs else None


def rollback() -> bool:
    """Przywróć z najnowszego backupu. W fork mode — git revert."""
    if is_fork_mode():
        # Fork: cofnij ostatni merge commit
        r = subprocess.run(
            ["git", "revert", "--no-edit", "HEAD"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        return r.returncode == 0

    latest = _latest_backup()
    if not latest:
        return False

    # bdos/
    backup_bdos = latest / "bdos"
    if backup_bdos.exists():
        if BDOS_PKG.exists():
            shutil.rmtree(BDOS_PKG)
        shutil.copytree(backup_bdos, BDOS_PKG)

    # pyproject.toml
    backup_pyproject = latest / "pyproject.toml"
    if backup_pyproject.exists():
        shutil.copy2(backup_pyproject, PROJECT_ROOT / "pyproject.toml")

    # CLAUDE.md
    backup_claude = latest / "CLAUDE.md"
    if backup_claude.exists():
        shutil.copy2(backup_claude, CLAUDE_MD)

    return True


# --- Sprawdzanie zmian w core ---

def check_local_changes() -> list[str]:
    """Sprawdź czy użytkownik ma lokalne zmiany w plikach core.

    Returns:
        Lista zmienionych plików (puste = brak zmian).
    """
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if result.returncode != 0:
            return []
        changed = result.stdout.strip().splitlines()
        # Filtruj: tylko pliki core (bdos/, pyproject.toml, tests/)
        core_files = [
            f for f in changed
            if f.startswith("bdos/") or f.startswith("tests/") or f == "pyproject.toml"
        ]
        return core_files
    except FileNotFoundError:
        return []


def check_for_updates(remote: str = "origin") -> str | None:
    """Sprawdź czy jest nowsza wersja (git fetch + rev-list).

    Returns:
        Informacja o aktualizacji lub None jeśli aktualne.
    """
    try:
        # Pobierz najnowsze info z remote
        r = subprocess.run(
            ["git", "fetch", remote],
            capture_output=True, text=True, cwd=PROJECT_ROOT, timeout=15,
        )
        if r.returncode != 0:
            return None

        # Porównaj HEAD z remote — ile commitów do przodu?
        branch = _get_remote_branch(remote)
        r = subprocess.run(
            ["git", "rev-list", f"HEAD..{remote}/{branch}", "--count"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode == 0 and int(r.stdout.strip()) > 0:
            return f"Dostępna aktualizacja z {remote} ({r.stdout.strip()} commitów)"
        return None
    except (FileNotFoundError, ValueError):
        return None


# --- Pełny update ---

def full_update(remote: str = "origin", force: bool = False) -> dict:
    """Pełny update: backup → git pull → pip install → regenerate.

    Args:
        remote: nazwa remote (domyślnie 'origin')
        force: True = kontynuuj mimo lokalnych zmian

    Returns:
        dict z krokami i statusami
    """
    # Fork mode — delegacja do fork_update()
    if is_fork_mode():
        return fork_update()

    # Ustaw pull.rebase false (idempotentne)
    subprocess.run(
        ["git", "config", "pull.rebase", "false"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )

    report: dict = {
        "backup": None,
        "local_changes": [],
        "git_pull": None,
        "pip_install": None,
        "regenerate": None,
        "tests": None,
        "config_updated": False,
        "up_to_date": False,
    }

    # 0. Sprawdź czy jest co aktualizować
    has_updates = check_for_updates(remote)
    if not has_updates:
        report["up_to_date"] = True
        # Regenerate mimo braku nowych commitów — mogły być ściągnięte ręcznie
        # (git pull/merge poza bdos update). Regenerate jest idempotentny.
        try:
            regenerate_claude_md()
            regenerate_settings()
            sync_skills_and_commands()
            report["regenerate"] = "OK"
        except Exception:
            pass
        return report

    # 1. Sprawdź lokalne zmiany
    report["local_changes"] = check_local_changes()
    if report["local_changes"] and not force:
        return report  # Przerwij — caller powinien ostrzec użytkownika

    # 2. Backup
    report["backup"] = backup()

    # 2.5 SHA przed pull
    sha_before = _get_head_sha()

    # 3. Git stash (jeśli są zmiany)
    stashed = False
    if report["local_changes"]:
        r = subprocess.run(
            ["git", "stash", "push", "-m", "bdos-update-auto-stash"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        stashed = r.returncode == 0 and "No local changes" not in r.stdout

    # 4. Git pull (wykryj master/main dynamicznie)
    branch = _get_remote_branch(remote)
    r = subprocess.run(
        ["git", "pull", remote, branch],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    if r.returncode != 0 and "settings.json" in (r.stderr + r.stdout):
        # settings.json jest generowany — odrzuć lokalną wersję i spróbuj ponownie
        subprocess.run(
            ["git", "checkout", ".claude/settings.json"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        r = subprocess.run(
            ["git", "pull", remote, branch],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )

    if r.returncode == 0:
        report["git_pull"] = "OK"
    else:
        report["git_pull"] = f"Błąd: {r.stderr.strip()}"
        # Git pull się nie powiódł — nie kontynuuj z regenerate na starym kodzie
        if stashed:
            subprocess.run(
                ["git", "stash", "pop"],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
            )
        return report

    # 4.5 SHA po pull
    sha_after = _get_head_sha()
    if sha_before or sha_after:
        save_update_sha(sha_before, sha_after)
        report["sha_before"] = sha_before
        report["sha_after"] = sha_after

    # 5. Instalacja zależności — uv sync (gdy .venv + uv) lub pip install (legacy)
    venv_path = PROJECT_ROOT / ".venv"
    uv_ok = False
    uv_bin = _find_uv() if venv_path.exists() else None
    if uv_bin:
        r = subprocess.run(
            [uv_bin, "sync", "--all-extras"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode == 0:
            report["pip_install"] = "OK (uv sync)"
        else:
            report["pip_install"] = f"Błąd uv sync: {r.stderr.strip()[:200]}"
        uv_ok = True

    if not uv_ok:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-e", ".[all]", "--quiet"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode == 0:
            report["pip_install"] = "OK"
        else:
            report["pip_install"] = f"Błąd: {r.stderr.strip()[:200]}"
            report["pip_warning"] = (
                "pip install się nie powiódł. Środowisko może być niespójne. "
                "Uruchom ręcznie: pip install -e .[all]"
            )

    # 6. Regeneruj — jako subprocess żeby użyć NOWEGO kodu po git pull
    # (w bieżącym procesie Python ma w pamięci stare moduły sprzed pull)
    r = subprocess.run(
        [sys.executable, "-m", "bdos.updater", "regenerate"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    if r.returncode == 0:
        report["regenerate"] = "OK"
    else:
        report["regenerate"] = f"Błąd: {r.stderr.strip()[:200]}"
        # Fallback: spróbuj z bieżącego procesu (lepsze niż nic)
        try:
            regenerate_claude_md()
            sync_skills_and_commands()
            report["regenerate"] = "OK (fallback)"
        except Exception as e:
            report["regenerate"] = f"Błąd regeneracji: {e}"

    # 7. Testy (tylko dla developerów)
    cfg_dev = load_config()
    if cfg_dev.get("developer"):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", "tests/", "-q", "--tb=short"],
                capture_output=True, text=True, cwd=PROJECT_ROOT,
                timeout=120,
            )
            if r.returncode == 0:
                report["tests"] = "OK"
            else:
                report["tests"] = f"Błędy: {r.stdout.strip()[-300:]}"
        except (subprocess.TimeoutExpired, FileNotFoundError):
            report["tests"] = "pominięte"

    # 8. Config
    cfg = load_config()
    cfg["version"] = _read_version()
    cfg["updated_at"] = date.today().isoformat()
    save_config(cfg)
    report["config_updated"] = True

    # 9. Git stash pop (jeśli był stash)
    if stashed:
        r = subprocess.run(
            ["git", "stash", "pop"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if r.returncode != 0:
            report["stash_pop_error"] = (
                "Twoje lokalne zmiany kolidują z nową wersją. "
                f"Kopia zapasowa w {BACKUP_DIR}. "
                "Napisz w Claude: 'pokaż mi co się zmieniło w aktualizacji'"
            )

    return report


# --- Wywołanie modułowe (python -m bdos.updater regenerate) ---

if __name__ == "__main__":
    import sys as _sys

    args = _sys.argv[1:]
    if not args or args[0] == "regenerate":
        create_my_skeleton()
        regenerate_claude_md()
        sync_skills_and_commands()
        regenerate_settings()
