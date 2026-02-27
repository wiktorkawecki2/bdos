"""Aktualizacja BDOS — regeneracja CLAUDE.md, sync komend, backup/restore.

Wywoływane z CLI: bdos update
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml


# --- Ścieżki ---
# Plik leży w bdos/updater.py → parent = bdos/, parent.parent = projekt
PROJECT_ROOT = Path(__file__).resolve().parent.parent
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
INTENTS_FILE = MY_DIR / "intents.yaml"
UPDATE_SHA_FILE = MY_DIR / ".last_update_sha"
BASE_PREFIX = "bdos-"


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
    """Zwróć intenty wymagające re-aplikacji (pliki zmienione w ostatnim update).

    Returns:
        Lista intentów których plik pojawił się w git diff between before/after SHA.
        Pusta lista jeśli brak SHA, brak intentów lub brak overlapu.
    """
    before, after = _read_update_sha()
    if not before or not after or before == after:
        return []

    intents = _read_intents()
    if not intents:
        return []

    # Git diff — lista zmienionych plików między SHA
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", before, after],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if result.returncode != 0:
            return []
        changed_files = set(result.stdout.strip().splitlines())
    except FileNotFoundError:
        return []

    # Overlap: intenty których plik jest w liście zmienionych
    pending = []
    for intent in intents:
        intent_file = intent.get("file", "")
        # Normalizuj separatory (Windows → Unix)
        intent_file_norm = intent_file.replace("\\", "/")
        if intent_file_norm in changed_files:
            pending.append(intent)

    return pending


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
    """Komenda do uruchomienia modułu Pythona z aktualnego interpretera.

    Używa sys.executable (pełna ścieżka do Pythona z venv),
    żeby hooki nie trafiały na systemowy Python.
    """
    exe = sys.executable.replace("\\", "/")
    return f'"{exe}" -m {module}'


def _build_hooks() -> dict:
    """Zbuduj hooki BDOS z pełną ścieżką do interpretera."""
    return {
        "hooks": {
            "SessionStart": [
                {
                    "matcher": "",
                    "hooks": [
                        {
                            "type": "command",
                            "command": _python_cmd("bdos.startup"),
                        }
                    ],
                }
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
                }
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


def regenerate_settings() -> str:
    """Generuj .claude/settings.json z hookami BDOS.

    Zachowuje istniejące ustawienia użytkownika (permissions itp.),
    nadpisuje tylko sekcję hooks.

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

    # Nadpisz tylko hooks + statusLine, zachowaj resztę (permissions, allowedTools itp.)
    existing["hooks"] = _build_hooks()["hooks"]
    existing["statusLine"] = _build_status_line()

    SETTINGS_FILE.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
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
        for sub in ["commands", "skills", "extensions"]:
            (MY_DIR / sub).mkdir(exist_ok=True)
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

def backup() -> str:
    """Backup core do _backup/. Zwraca ścieżkę."""
    if BACKUP_DIR.exists():
        shutil.rmtree(BACKUP_DIR)
    BACKUP_DIR.mkdir()

    # bdos/
    shutil.copytree(BDOS_PKG, BACKUP_DIR / "bdos")
    # pyproject.toml
    pyproject = PROJECT_ROOT / "pyproject.toml"
    if pyproject.exists():
        shutil.copy2(pyproject, BACKUP_DIR / "pyproject.toml")
    # CLAUDE.md
    if CLAUDE_MD.exists():
        shutil.copy2(CLAUDE_MD, BACKUP_DIR / "CLAUDE.md")

    return str(BACKUP_DIR)


def rollback() -> bool:
    """Przywróć z _backup/. Zwraca True jeśli sukces."""
    if not BACKUP_DIR.exists():
        return False

    # bdos/
    backup_bdos = BACKUP_DIR / "bdos"
    if backup_bdos.exists():
        if BDOS_PKG.exists():
            shutil.rmtree(BDOS_PKG)
        shutil.copytree(backup_bdos, BDOS_PKG)

    # pyproject.toml
    backup_pyproject = BACKUP_DIR / "pyproject.toml"
    if backup_pyproject.exists():
        shutil.copy2(backup_pyproject, PROJECT_ROOT / "pyproject.toml")

    # CLAUDE.md
    backup_claude = BACKUP_DIR / "CLAUDE.md"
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
    """Sprawdź czy jest nowsza wersja (git fetch --dry-run).

    Returns:
        Informacja o aktualizacji lub None jeśli aktualne.
    """
    try:
        result = subprocess.run(
            ["git", "fetch", "--dry-run", remote],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )
        if result.stderr.strip():
            return f"Dostępna aktualizacja z {remote}"
        return None
    except FileNotFoundError:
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
    report: dict = {
        "backup": None,
        "local_changes": [],
        "git_pull": None,
        "pip_install": None,
        "regenerate": None,
        "sync_commands": None,
        "config_updated": False,
        "up_to_date": False,
    }

    # 0. Sprawdź czy jest co aktualizować
    has_updates = check_for_updates(remote)
    if not has_updates:
        report["up_to_date"] = True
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

    # 4. Git pull
    r = subprocess.run(
        ["git", "pull", remote, "master"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    if r.returncode == 0:
        report["git_pull"] = "OK"
    else:
        report["git_pull"] = f"Błąd: {r.stderr.strip()}"

    # 4.5 SHA po pull
    sha_after = _get_head_sha()
    if sha_before or sha_after:
        save_update_sha(sha_before, sha_after)
        report["sha_before"] = sha_before
        report["sha_after"] = sha_after

    # 5. Pip install
    r = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-e", ".[all]", "--quiet"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    report["pip_install"] = "OK" if r.returncode == 0 else f"Błąd: {r.stderr.strip()[:200]}"

    # 6. Regeneruj
    regenerate_claude_md()
    report["regenerate"] = "OK"

    # 7. Sync komend
    report["sync_commands"] = sync_commands()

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
