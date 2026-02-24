"""Wrapper kompatybilności — logika przeniesiona do bdos/updater.py.

Użycie CLI:  bdos update --regenerate
Alternatywa: python update.py regenerate
"""

from bdos.updater import *  # noqa: F401,F403
from bdos.updater import (
    regenerate_claude_md,
    sync_commands,
    backup,
    rollback,
    full_update,
)

import sys


def main():
    """Punkt wejścia CLI (python update.py <akcja>)."""
    if len(sys.argv) < 2:
        print("Użycie: python update.py <akcja>")
        print("  regenerate  — przelicza CLAUDE.md i komendy")
        print("  backup      — backup core do _backup/")
        print("  rollback    — przywróć z _backup/")
        print("  full        — pełny update (backup + git pull + regenerate)")
        return

    action = sys.argv[1].lower()

    print()
    print("  BDOS — Aktualizacja")
    print("  " + "=" * 36)
    print()

    if action == "regenerate":
        path = regenerate_claude_md()
        print(f"  [OK] CLAUDE.md wygenerowany: {path}")
        report = sync_commands()
        base = len(report.get("base_skills", []))
        user = len(report.get("user_skills", []))
        print(f"  [OK] Skille: {base} bazowych, {user} Twoich")

    elif action == "backup":
        path = backup()
        print(f"  [OK] Backup: {path}")

    elif action == "rollback":
        ok = rollback()
        print("  [OK] Przywrócono z backupu" if ok else "  [!] Rollback nie powiódł się")

    elif action == "full":
        force = "--force" in sys.argv
        remote = "origin"
        for i, arg in enumerate(sys.argv):
            if arg == "--remote" and i + 1 < len(sys.argv):
                remote = sys.argv[i + 1]
        report = full_update(remote=remote, force=force)
        if report.get("backup"):
            print(f"  [OK] Backup: {report['backup']}")
        if report.get("git_pull"):
            print(f"  [OK] Git pull: {report['git_pull']}")
        if report.get("regenerate"):
            print("  [OK] CLAUDE.md przeregenerowany")

    else:
        print(f"  [!] Nieznana akcja: {action}")

    print()


if __name__ == "__main__":
    main()
