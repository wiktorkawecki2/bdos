"""Aktualizacja GADS — regeneracja CLAUDE.md, sync komend, backup/restore.

Użycie:
    python update.py regenerate   — przelicza CLAUDE.md i komendy
    python update.py backup       — backup core do _backup/
    python update.py rollback     — przywróć z _backup/
    python update.py migrate      — jednorazowa migracja (bydzic-* → gads-*, tworzenie my/)
    python update.py full         — pełny update: backup + git pull + pip install + regenerate

Wywoływane też z CLI: gads update
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml


# --- Ścieżki ---

PROJECT_ROOT = Path(__file__).resolve().parent
GADS_PKG = PROJECT_ROOT / "gads"
TEMPLATE_DIR = GADS_PKG / "data" / "claude"
TEMPLATE_FILE = TEMPLATE_DIR / "CLAUDE_BASE.md"
TEMPLATE_COMMANDS = TEMPLATE_DIR / "commands"
TEMPLATE_SKILLS = TEMPLATE_DIR / "skills"
MY_DIR = PROJECT_ROOT / "my"
CLAUDE_MD = PROJECT_ROOT / "CLAUDE.md"
COMMANDS_DIR = PROJECT_ROOT / ".claude" / "commands"
SKILLS_DIR = PROJECT_ROOT / ".claude" / "skills"
BACKUP_DIR = PROJECT_ROOT / "_backup"
CONFIG_FILE = PROJECT_ROOT / "gads_config.yaml"
BASE_PREFIX = "gads-"


# --- Konfiguracja ---

def load_config() -> dict:
    """Wczytaj gads_config.yaml (tworzy domyślny jeśli brak)."""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return _default_config()


def save_config(cfg: dict) -> None:
    """Zapisz gads_config.yaml."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def _default_config() -> dict:
    return {
        "version": _read_version(),
        "updated_at": date.today().isoformat(),
        "upstream_url": "https://github.com/liveads-pl/BIDZ-OS.git",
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
    """Odczytaj wersję z gads/__init__.py."""
    init_file = GADS_PKG / "__init__.py"
    if init_file.exists():
        for line in init_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("__version__"):
                return line.split("=")[1].strip().strip('"').strip("'")
    return "0.1.0"


# --- Regeneracja CLAUDE.md ---

def regenerate_claude_md() -> str:
    """Generuj CLAUDE.md z szablonu + my/knowledge + my/CLAUDE.md.

    Returns:
        Ścieżka do wygenerowanego pliku.
    """
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Brak szablonu: {TEMPLATE_FILE}")

    template = TEMPLATE_FILE.read_text(encoding="utf-8")

    # --- Wiedza użytkownika (inline treść, nie nazwy plików) ---
    knowledge_section = ""
    knowledge_dir = MY_DIR / "knowledge"
    max_inline_chars = 10_000  # Limit łącznej treści inline
    if knowledge_dir.exists():
        md_files = sorted(knowledge_dir.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
        md_files = [f for f in md_files if f.name.lower() != "readme.md"]
        if md_files:
            parts = []
            total_chars = 0
            overflow = []
            for f in md_files:
                content = f.read_text(encoding="utf-8").strip()
                if not content:
                    continue
                if total_chars + len(content) > max_inline_chars and parts:
                    overflow.append(f.name)
                    continue
                parts.append(f"### Wiedza: {f.name}\n\n{content}")
                total_chars += len(content)
            if overflow:
                parts.append(
                    "\n_Pozostałe pliki wiedzy (przeczytaj w razie potrzeby): "
                    + ", ".join(f"`my/knowledge/{n}`" for n in overflow)
                    + "_"
                )
            knowledge_section = "\n\n".join(parts)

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
        "            my/knowledge/*.md (wiedza)\n"
        "     Potem: gads update --regenerate\n"
        "-->\n\n"
    )

    result = header + template

    # Wstaw wiedzę użytkownika
    if knowledge_section:
        result = result.replace("<!-- KNOWLEDGE_USER -->", knowledge_section)
    else:
        result = result.replace(
            "<!-- KNOWLEDGE_USER -->",
            "_Brak plików wiedzy. Dodaj pliki .md do katalogu my/knowledge/ i uruchom: gads update --regenerate_",
        )

    # Wstaw CLAUDE.md użytkownika
    if user_claude:
        result = result.replace("<!-- CLAUDE_USER -->", user_claude)
    else:
        result = result.replace(
            "<!-- CLAUDE_USER -->",
            "_Brak dodatkowych instrukcji. Edytuj my/CLAUDE.md i uruchom: gads update --regenerate_",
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

    # Sprawdź my/knowledge/*.md
    knowledge_dir = MY_DIR / "knowledge"
    if knowledge_dir.exists():
        for f in knowledge_dir.glob("*.md"):
            if f.name.lower() != "readme.md" and f.stat().st_mtime > claude_mtime:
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

    # Bazowe skille (.claude/skills/gads-*)
    if SKILLS_DIR.exists():
        for d in sorted(SKILLS_DIR.iterdir()):
            if d.is_dir() and d.name.startswith(BASE_PREFIX):
                desc = _extract_skill_description(d / "SKILL.md")
                result["base_skills"].append((d.name, desc))

    # User skille (.claude/skills/ bez gads-*)
    if SKILLS_DIR.exists():
        for d in sorted(SKILLS_DIR.iterdir()):
            if d.is_dir() and not d.name.startswith(BASE_PREFIX):
                desc = _extract_skill_description(d / "SKILL.md")
                result["user_skills"].append((d.name, desc))

    # User komendy (.claude/commands/ bez gads-*)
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


# --- Sync skilli i komend ---

def sync_commands() -> dict:
    """Synchronizuj skille i komendy. Wrapper na sync_skills_and_commands()."""
    return sync_skills_and_commands()


def sync_skills_and_commands() -> dict:
    """Synchronizuj skille (auto-wywoływane) i komendy (ręczne).

    Skille: gads/data/claude/skills/ → .claude/skills/ (bazowe)
            my/skills/ → .claude/skills/ (user)
    Komendy: gads/data/claude/commands/ → .claude/commands/ (bazowe, legacy)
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

    # 1. Usuń stare bazowe skille (gads-*)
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

    # 3. Kopiuj skille użytkownika (pomijaj gads-*)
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

    # 4. Wyczyść .claude/commands/ (bazowe gads-* + stare user)
    for f in COMMANDS_DIR.glob("*.md"):
        f.unlink()

    # 5. Kopiuj bazowe komendy z szablonu (jeśli istnieją)
    if TEMPLATE_COMMANDS.exists():
        for f in TEMPLATE_COMMANDS.glob(f"{BASE_PREFIX}*.md"):
            dest = COMMANDS_DIR / f.name
            shutil.copy2(f, dest)
            report["base_commands"].append(f.name)

    # 6. Kopiuj komendy użytkownika (pomijaj gads-*)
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

    return report


# --- Szkielet my/ ---

def create_my_skeleton() -> bool:
    """Utwórz katalog my/ ze szkieletem (jeśli nie istnieje).

    Returns:
        True jeśli utworzono, False jeśli już istniał.
    """
    if MY_DIR.exists():
        # Upewnij się że podkatalogi istnieją
        for sub in ["knowledge", "commands", "skills", "extensions"]:
            (MY_DIR / sub).mkdir(exist_ok=True)
        return False

    MY_DIR.mkdir()

    # knowledge/
    knowledge_dir = MY_DIR / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "README.md").write_text(
        "# Wiedza użytkownika\n\n"
        "Wrzuć tu pliki `.md` z wiedzą specyficzną dla Twoich kont.\n\n"
        "Przykłady:\n"
        "- `moje-zasady-reklam.md` — Twoje zasady tworzenia reklam\n"
        "- `sezonowosc.md` — sezonowe wzorce w Twoich kampaniach\n"
        "- `slownik-branzy.md` — terminy specyficzne dla Twojej branży\n\n"
        "Po dodaniu pliku uruchom: `gads update --regenerate`\n"
        "— wiedza zostanie dołączona do CLAUDE.md i Claude będzie z niej korzystać.\n",
        encoding="utf-8",
    )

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
        "**Uwaga**: Nie używaj prefixu `gads-` — jest zarezerwowany dla bazowych komend systemu.\n\n"
        "Po dodaniu komendy uruchom: `gads update --regenerate`\n",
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
        "3. Uruchom: `gads update --regenerate`\n\n"
        "## Ważne\n\n"
        "- `description` pisz po angielsku — Claude Code tego wymaga do auto-wykrywania\n"
        "- Treść skilla (pod nagłówkiem YAML) może być po polsku\n"
        "- **Nie używaj prefixu `gads-`** — zarezerwowany dla bazowych skilli systemu\n",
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
        "     Po edycji uruchom: gads update --regenerate -->\n\n"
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

    # gads/
    shutil.copytree(GADS_PKG, BACKUP_DIR / "gads")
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

    # gads/
    backup_gads = BACKUP_DIR / "gads"
    if backup_gads.exists():
        if GADS_PKG.exists():
            shutil.rmtree(GADS_PKG)
        shutil.copytree(backup_gads, GADS_PKG)

    # pyproject.toml
    backup_pyproject = BACKUP_DIR / "pyproject.toml"
    if backup_pyproject.exists():
        shutil.copy2(backup_pyproject, PROJECT_ROOT / "pyproject.toml")

    # CLAUDE.md
    backup_claude = BACKUP_DIR / "CLAUDE.md"
    if backup_claude.exists():
        shutil.copy2(backup_claude, CLAUDE_MD)

    return True


# --- Migracja (jednorazowa) ---

def migrate() -> dict:
    """Jednorazowa migracja: bydzic-* → my/commands/, tworzenie my/, regeneracja.

    Returns:
        dict z kluczami: my_created, commands_migrated, claude_backed_up, already_migrated
    """
    cfg = load_config()
    report: dict = {
        "my_created": False,
        "commands_migrated": [],
        "claude_backed_up": False,
        "already_migrated": cfg.get("migrated", False),
    }

    if report["already_migrated"]:
        return report

    # 1. Utwórz my/ (jeśli brak)
    report["my_created"] = create_my_skeleton()

    # 2. Usuń stare komendy (bydzic-* i gads-*) — zastąpione przez skille
    if COMMANDS_DIR.exists():
        for f in COMMANDS_DIR.glob("bydzic-*.md"):
            f.unlink()
            report["commands_migrated"].append(f"{f.name} → skill {BASE_PREFIX}{f.name.replace('bydzic-', '').replace('.md', '')}")
        for f in COMMANDS_DIR.glob(f"{BASE_PREFIX}*.md"):
            f.unlink()
            report["commands_migrated"].append(f"{f.name} → skill {f.stem}")

    # 3. Backup CLAUDE.md (jeśli istnieje i nie jest generowany)
    if CLAUDE_MD.exists():
        content = CLAUDE_MD.read_text(encoding="utf-8")
        if "TEN PLIK JEST GENEROWANY" not in content:
            backup_path = MY_DIR / "CLAUDE_backup.md"
            shutil.copy2(CLAUDE_MD, backup_path)
            report["claude_backed_up"] = True

    # 4. Regeneruj
    regenerate_claude_md()
    sync_commands()

    # 5. Oznacz jako zmigrowane
    cfg["migrated"] = True
    cfg["updated_at"] = date.today().isoformat()
    save_config(cfg)

    return report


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
        # Filtruj: tylko pliki core (gads/, pyproject.toml, tests/)
        core_files = [
            f for f in changed
            if f.startswith("gads/") or f.startswith("tests/") or f == "pyproject.toml"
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
        "migrate": None,
        "regenerate": None,
        "sync_commands": None,
        "config_updated": False,
    }

    # 1. Sprawdź lokalne zmiany
    report["local_changes"] = check_local_changes()
    if report["local_changes"] and not force:
        return report  # Przerwij — caller powinien ostrzec użytkownika

    # 2. Backup
    report["backup"] = backup()

    # 3. Git stash (jeśli są zmiany)
    stashed = False
    if report["local_changes"]:
        r = subprocess.run(
            ["git", "stash", "push", "-m", "gads-update-auto-stash"],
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

    # 5. Pip install
    r = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-e", ".[all]", "--quiet"],
        capture_output=True, text=True, cwd=PROJECT_ROOT,
    )
    report["pip_install"] = "OK" if r.returncode == 0 else f"Błąd: {r.stderr.strip()[:200]}"

    # 6. Migracja (jednorazowa)
    report["migrate"] = migrate()

    # 7. Regeneruj
    regenerate_claude_md()
    report["regenerate"] = "OK"

    # 8. Sync komend
    report["sync_commands"] = sync_commands()

    # 9. Config
    cfg = load_config()
    cfg["version"] = _read_version()
    cfg["updated_at"] = date.today().isoformat()
    save_config(cfg)
    report["config_updated"] = True

    # 10. Git stash pop (jeśli był stash)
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


# --- CLI ---

def _print_report(action: str, data) -> None:
    """Wyświetl raport z operacji."""
    if action == "regenerate":
        print(f"  [OK] CLAUDE.md wygenerowany: {data}")

    elif action == "sync":
        print(f"  [OK] Komendy zsynchronizowane")
        if data.get("base_synced"):
            print(f"       Bazowe: {', '.join(data['base_synced'])}")
        if data.get("user_synced"):
            print(f"       Twoje:  {', '.join(data['user_synced'])}")

    elif action == "migrate":
        if data.get("already_migrated"):
            print("  [OK] Migracja już wykonana — pomijam")
        else:
            if data.get("my_created"):
                print("  [OK] Utworzono katalog my/ (Twoja przestrzeń)")
            if data.get("commands_migrated"):
                print("  [OK] Przeniesiono komendy:")
                for c in data["commands_migrated"]:
                    print(f"       {c}")
            if data.get("claude_backed_up"):
                print("  [OK] Stary CLAUDE.md → my/CLAUDE_backup.md")

    elif action == "backup":
        print(f"  [OK] Backup: {data}")

    elif action == "rollback":
        if data:
            print("  [OK] Przywrócono z backupu")
        else:
            print("  [!] Rollback nie powiódł się")

    elif action == "full":
        if data.get("local_changes") and not data.get("backup"):
            print("  [!] Masz lokalne zmiany w plikach core:")
            for f in data["local_changes"]:
                print(f"       {f}")
            print("  Aktualizacja nadpisze te pliki. Kopia zapasowa w _backup/.")
            print("  Uruchom z --force żeby kontynuować.")
            return
        if data.get("backup"):
            print(f"  [OK] Backup: {data['backup']}")
        if data.get("git_pull"):
            print(f"  [OK] Git pull: {data['git_pull']}")
        if data.get("pip_install"):
            print(f"  [OK] Pip install: {data['pip_install']}")
        if data.get("regenerate"):
            print("  [OK] CLAUDE.md przeregenerowany")
        if data.get("sync_commands"):
            synced = data["sync_commands"]
            total = len(synced.get("base_synced", [])) + len(synced.get("user_synced", []))
            print(f"  [OK] Komendy zsynchronizowane ({total})")
        if data.get("config_updated"):
            print("  [OK] Konfiguracja zaktualizowana")
        if data.get("stash_pop_error"):
            print(f"  [!] {data['stash_pop_error']}")


def main():
    """Punkt wejścia CLI (python update.py <akcja>)."""
    if len(sys.argv) < 2:
        print("Użycie: python update.py <akcja>")
        print("  regenerate  — przelicza CLAUDE.md i komendy")
        print("  backup      — backup core do _backup/")
        print("  rollback    — przywróć z _backup/")
        print("  migrate     — jednorazowa migracja")
        print("  full        — pełny update (backup + git pull + regenerate)")
        return

    action = sys.argv[1].lower()

    print()
    print("  GADS — Aktualizacja")
    print("  " + "=" * 36)
    print()

    if action == "regenerate":
        path = regenerate_claude_md()
        _print_report("regenerate", path)
        report = sync_commands()
        _print_report("sync", report)

    elif action == "backup":
        path = backup()
        _print_report("backup", path)

    elif action == "rollback":
        ok = rollback()
        _print_report("rollback", ok)

    elif action == "migrate":
        report = migrate()
        _print_report("migrate", report)

    elif action == "full":
        force = "--force" in sys.argv
        remote = "origin"
        for i, arg in enumerate(sys.argv):
            if arg == "--remote" and i + 1 < len(sys.argv):
                remote = sys.argv[i + 1]
        report = full_update(remote=remote, force=force)
        _print_report("full", report)

    else:
        print(f"  [!] Nieznana akcja: {action}")

    print()


if __name__ == "__main__":
    main()
