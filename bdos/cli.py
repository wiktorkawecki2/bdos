"""CLI — komendy bdos."""

import sys
import platform
from typing import Optional

if platform.system() == "Windows":
    sys.stdout.reconfigure(encoding="utf-8")

import typer
from rich.console import Console

from bdos import connect, BdosContext
from bdos.core.formatter import Formatter
from bdos.core.registry import Registry

app = typer.Typer(name="bdos", help="Zarządzanie Google Ads", no_args_is_help=True)
console = Console()
formatter = Formatter()


@app.command()
def version():
    """Pokaż wersję BDOS."""
    from bdos import __version__
    console.print(f"BDOS AI v{__version__}")


def _get_ctx(alias: str) -> BdosContext:
    """Załaduj kontekst konta (connect wrapper dla CLI)."""
    return connect(alias)


def _check_stale():
    """Jednolinijkowe ostrzeżenie jeśli pliki w my/ nowsze niż CLAUDE.md."""
    try:
        from bdos.updater import check_stale_files
        if check_stale_files():
            console.print("  [yellow]Masz nowe pliki w my/ — odpal: bdos update --regenerate[/yellow]")
    except Exception:
        pass


# --- Konta ---

@app.command()
def accounts():
    """Lista kont."""
    registry = Registry()
    accs = registry.all()
    if not accs:
        console.print("[yellow]Brak kont. Napisz 'Dodaj konto' w Claude.[/yellow]")
        return
    for a in accs:
        masked_id = f"***-***-{a.id[-4:]}" if len(a.id) >= 4 else "***"
        console.print(f"  [bold]{a.alias}[/bold]  {a.name}  ({masked_id})  "
                       f"reguł: {len(a.rules)}")


@app.command()
def auth(
    add: Optional[str] = typer.Option(None, "--add", help="Dodaj scope: sheets"),
):
    """Autoryzacja Google — otwiera przeglądarkę, token wraca automatycznie."""
    from pathlib import Path
    import yaml
    from google_auth_oauthlib.flow import InstalledAppFlow

    SCOPE_ADS = "https://www.googleapis.com/auth/adwords"
    SCOPE_SHEETS = "https://www.googleapis.com/auth/spreadsheets"

    bdos_dir = Path.home() / ".bdos"
    cred_path = bdos_dir / "credentials.yaml"

    # Walidacja --add
    if add and add != "sheets":
        console.print(f"[red]Nieznany scope: {add}. Dostępne: sheets[/red]")
        return

    # Scope'y — Ads zawsze, Sheets tylko gdy --add sheets
    if add == "sheets":
        scopes = [SCOPE_ADS, SCOPE_SHEETS]
        console.print("\n[bold]Dodaję uprawnienie Google Sheets[/bold]")
        console.print("Nowy token będzie miał dostęp do Google Ads + Google Sheets\n")
    else:
        scopes = [SCOPE_ADS]
        console.print("\n[bold]Autoryzacja Google Ads[/bold]\n")

    # Credentials — TYLKO z pliku, nigdy nie pytamy w terminalu
    if not cred_path.exists():
        console.print(f"[red]Brak konfiguracji.[/red]")
        console.print(f"Uzupełnij dane wg instrukcji w [bold]README.md[/bold]")
        return

    with open(cred_path) as f:
        existing = yaml.safe_load(f) or {}
    client_id = existing.get("client_id", "")
    client_secret = existing.get("client_secret", "")
    developer_token = existing.get("developer_token", "")
    mcc_id = existing.get("mcc_id", "")

    if not client_id or not client_secret or "WKLEJ_TUTAJ" in (client_id, client_secret):
        console.print(f"[red]Brak lub niezupełnione dane.[/red]")
        console.print(f"Uzupełnij dane wg instrukcji w [bold]README.md[/bold]")
        return

    # OAuth flow
    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, scopes=scopes)

    console.print("\nOtwieram przeglądarkę — zaloguj się na konto Google i kliknij [bold]Zezwól[/bold]")
    console.print("[dim]Czekam na odpowiedź...[/dim]\n")

    try:
        creds = flow.run_local_server(
            port=8085,
            access_type="offline",
            prompt="consent",
            success_message="Gotowe! Możesz zamknąć tę kartę i wrócić do terminala.",
            open_browser=True,
        )
    except OSError:
        console.print("[red]Port 8085 jest zajęty. Zamknij program który go używa i spróbuj ponownie.[/red]")
        return
    except Exception as exc:
        console.print(f"[red]Błąd autoryzacji: {exc}[/red]")
        return

    if not creds.refresh_token:
        console.print("[red]Nie otrzymano refresh tokena. Spróbuj ponownie z bdos auth.[/red]")
        return

    # Zapis
    bdos_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": creds.refresh_token,
        "developer_token": developer_token,
    }
    if mcc_id:
        data["mcc_id"] = mcc_id

    with open(cred_path, "w") as f:
        yaml.dump(data, f, default_flow_style=False)

    # Ogranicz uprawnienia — tylko właściciel może czytać (Mac/Linux)
    import platform
    if platform.system() != "Windows":
        import os, stat
        os.chmod(cred_path, stat.S_IRUSR | stat.S_IWUSR)  # chmod 600

    console.print(f"\n[green]Refresh token zapisany. Gotowe![/green]")

    if not add:
        console.print("\nNastępny krok: napisz [bold]'Dodaj konto'[/bold] w Claude.")


@app.command()
def config():
    """Otwórz plik credentials.yaml w edytorze tekstu."""
    from pathlib import Path
    import platform
    import subprocess
    import shutil

    bdos_dir = Path.home() / ".bdos"
    bdos_dir.mkdir(exist_ok=True)
    cred_path = bdos_dir / "credentials.yaml"

    # Jeśli plik nie istnieje — skopiuj szablon
    if not cred_path.exists():
        template = Path(__file__).parent / "data" / "templates" / "credentials.yaml"
        if template.exists():
            shutil.copy2(template, cred_path)
        else:
            # Minimalny szablon
            cred_path.write_text(
                '# UWAGA: Ten plik zawiera dane dostępowe. Nie udostępniaj, nie commituj.\n'
                'client_id: "YOUR_CLIENT_ID.apps.googleusercontent.com"\n'
                'client_secret: "YOUR_CLIENT_SECRET"\n'
                'developer_token: "YOUR_DEVELOPER_TOKEN"\n'
                'mcc_id: "1234567890"\n'
            )
        if platform.system() != "Windows":
            import os, stat
            os.chmod(cred_path, stat.S_IRUSR | stat.S_IWUSR)

    # Otwórz w domyślnym edytorze
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", "-t", str(cred_path)])
    elif system == "Windows":
        subprocess.Popen(["notepad", str(cred_path)])
    else:
        import shutil as _shutil
        editor = os.environ.get("EDITOR", "nano").strip()
        if not _shutil.which(editor):
            editor = "nano"
        subprocess.Popen([editor, str(cred_path)])

    console.print(f"\n  Otwieram: [bold]{cred_path}[/bold]")
    console.print("  Uzupełnij dane, zapisz i uruchom: [bold]bdos auth[/bold]\n")


# --- Zapytania ---

@app.command()
def query(
    alias: str,
    entity: str,
    metrics: Optional[str] = typer.Option(None, help="Metryki: cost,conversions,cpa"),
    filters: Optional[list[str]] = typer.Option(None, "--filter", "-f", help="Filtry"),
    days: int = typer.Option(30, help="Zakres dni"),
    sort: Optional[str] = typer.Option(None, help="Sortowanie: cost_desc"),
    limit: Optional[int] = typer.Option(None, help="Limit wierszy"),
    segment: Optional[str] = typer.Option(None, help="Segment: date, device"),
):
    """Zapytanie do Google Ads."""
    _check_stale()
    ctx = _get_ctx(alias)

    metrics_list = metrics.split(",") if metrics else None
    result = ctx.engine.execute(
        entity=entity, metrics=metrics_list, filters=filters,
        segment_by=segment, sort=sort, limit=limit, days=days,
    )
    console.print(formatter.query_for_cli(result))


@app.command()
def raw(alias: str, gaql: str):
    """Surowe zapytanie GAQL."""
    ctx = _get_ctx(alias)
    data = ctx.client.query(gaql)
    for row in data[:30]:
        console.print(str(row))
    if len(data) > 30:
        console.print(f"... i {len(data) - 30} więcej")


# --- Diagnostyka ---

@app.command()
def diagnose(
    alias: str,
    days: Optional[int] = typer.Option(None, help="Zakres dni"),
    severity: Optional[str] = typer.Option(None, help="Filtruj: high, medium, low"),
):
    """Diagnostyka konta wg reguł."""
    _check_stale()
    from bdos.engine.rule_engine import RuleEngine

    if alias == "all":
        registry = Registry()
        for acc in registry.all():
            console.print(f"\n[bold]═══ {acc.name} ({acc.alias}) ═══[/bold]")
            _run_diagnose(acc.alias, days, severity)
        return

    _run_diagnose(alias, days, severity)


def _run_diagnose(alias: str, days: int | None, severity: str | None):
    from bdos.engine.rule_engine import RuleEngine
    ctx = _get_ctx(alias)
    rule_engine = RuleEngine(engine=ctx.engine)
    report = rule_engine.run(ctx.account, days=days)

    if severity:
        report.findings = [f for f in report.findings if f.severity == severity]

    console.print(formatter.diagnostic_for_cli(report))


@app.command()
def compare(
    alias: str,
    period: str = typer.Option("week", help="Okres: week, month"),
):
    """Porównanie z poprzednim okresem."""
    _check_stale()
    ctx = _get_ctx(alias)

    days = 7 if period == "week" else 30

    current = ctx.engine.execute(entity="campaigns", metrics=["cost", "conversions",
                                 "conv_value", "cpa", "ctr"], days=days)
    # Agreguj
    cur_agg = _aggregate(current.data)

    # Poprzedni okres
    from datetime import datetime, timedelta
    end = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=days * 2)).strftime("%Y-%m-%d")

    prev = ctx.engine.execute(entity="campaigns", metrics=["cost", "conversions",
                              "conv_value", "cpa", "ctr"],
                              date_from=start, date_to=end)
    prev_agg = _aggregate(prev.data)

    text = formatter.compare_for_text(ctx.account.name, cur_agg, prev_agg,
                                      f"ten {period} vs poprzedni")
    console.print(text)


def _aggregate(data: list[dict]) -> dict:
    """Sumuje metryki ze wszystkich kampanii."""
    agg: dict = {}
    sum_keys = ["cost", "conversions", "conv_value", "clicks", "impressions"]
    for row in data:
        for k in sum_keys:
            if k in row and isinstance(row[k], (int, float)):
                agg[k] = agg.get(k, 0) + row[k]
    # CPA
    if agg.get("conversions", 0) > 0:
        agg["cpa"] = round(agg.get("cost", 0) / agg["conversions"], 2)
    # ROAS (procent — spójne z _add_derived: 367 = 367%)
    if agg.get("cost", 0) > 0:
        agg["roas"] = int(round((agg.get("conv_value", 0) / agg["cost"]) * 100))
    return agg


# --- Reguły ---

@app.command()
def rules(alias: str):
    """Pokaż reguły diagnostyczne konta."""
    registry = Registry()
    account = registry.get(alias)

    if not account.rules:
        console.print(f"[yellow]Konto '{alias}' nie ma reguł.[/yellow]")
        return

    severity_icons = {"high": "🔴", "medium": "🟡", "low": "🟢"}
    for r in account.rules:
        icon = severity_icons.get(r.severity, "⚪")
        compare = " [trend]" if r.compare else ""
        console.print(f"  {icon} {r.severity.upper()}: {r.name} — "
                       f"{r.entity} — {r.condition}{compare}")


# --- Cache ---

@app.command()
def cache(
    action: str = typer.Argument("stats", help="stats lub clear"),
    alias: Optional[str] = typer.Argument(None),
):
    """Zarządzanie cache."""
    from bdos.core.store import Store
    store = Store()
    if action == "stats":
        s = store.cache_stats()
        console.print(f"  Wpisów: {s['entries']}, wierszy: {s['total_rows']}")
    elif action == "clear":
        account_id = None
        if alias:
            registry = Registry()
            account_id = registry.get(alias).id
        store.cache_clear(account_id)
        console.print("[green]OK: Cache wyczyszczony.[/green]")


# --- Commands / Skills ---

@app.command()
def commands():
    """Lista dostępnych skilli i komend."""
    from bdos.updater import list_all_skills_and_commands

    data = list_all_skills_and_commands()

    if data["base_skills"]:
        console.print("\n  [bold]Bazowe (auto-wywoływane przez Claude):[/bold]")
        for name, desc in data["base_skills"]:
            short = desc[:60] + "..." if len(desc) > 60 else desc
            console.print(f"    [cyan]{name:30s}[/cyan] {short}")

    if data["user_skills"]:
        console.print("\n  [bold]Twoje skille:[/bold]")
        for name, desc in data["user_skills"]:
            short = desc[:60] + "..." if len(desc) > 60 else desc
            console.print(f"    [green]{name:30s}[/green] {short}")

    if data["user_commands"]:
        console.print("\n  [bold]Twoje komendy (ręczne — /nazwa):[/bold]")
        for name, desc in data["user_commands"]:
            short = desc[:60] + "..." if len(desc) > 60 else desc
            console.print(f"    [green]{name:30s}[/green] {short}")

    if not any(data.values()):
        console.print("  [dim]Brak skilli i komend. Uruchom: bdos update --regenerate[/dim]")

    console.print()


# --- Fork ---

@app.command("fork-init")
def fork_init_cmd(
    url: str = typer.Argument(..., help="URL Twojego repozytorium GitHub"),
):
    """Podłącz własne repozytorium GitHub do BDOS."""
    from bdos.updater import fork_init

    console.print()
    console.print("  [bold]Podłączanie Twojego repozytorium...[/bold]")
    console.print()

    report = fork_init(url)

    if report["errors"]:
        for err in report["errors"]:
            console.print(f"  [red]✗ {err}[/red]")
        console.print()
        return

    for step in report["steps"]:
        console.print(f"  [green]✓[/green] {step}")

    if report["warnings"]:
        console.print()
        for warn in report["warnings"]:
            console.print(f"  [yellow]⚠ {warn}[/yellow]")

    if report["success"]:
        console.print()
        console.print("  [bold green]Własne repo podłączone![/bold green]")
        console.print()
        console.print("  [bold]Następne kroki — wklej w terminal:[/bold]")
        console.print("    git add -A && git commit -m \"BDOS setup\" && git push -u origin master")
        console.print()
        console.print("  [bold]Aktualizacja BDOS:[/bold]")
        console.print("    bdos update")
        console.print()


# --- Update ---

@app.command()
def update(
    check: bool = typer.Option(False, "--check", help="Sprawdź czy jest nowsza wersja"),
    regenerate: bool = typer.Option(False, "--regenerate", help="Przelicz CLAUDE.md i komendy"),
    do_rollback: bool = typer.Option(False, "--rollback", help="Przywróć z backupu"),
    remote: str = typer.Option("origin", "--remote", help="Remote do git pull"),
    force: bool = typer.Option(False, "--force", help="Kontynuuj mimo lokalnych zmian"),
):
    """Aktualizacja BDOS — core, CLAUDE.md, komendy."""
    from bdos import updater

    console.print()

    # Fork mode → sprawdzaj upstream, nie origin
    if updater.is_fork_mode():
        remote = "upstream"

    if check:
        from bdos import __version__
        console.print(f"  [bold]Sprawdzanie aktualizacji BDOS AI...[/bold]")
        console.print(f"  Twoja wersja: [cyan]v{__version__}[/cyan]")
        console.print()
        result = updater.check_for_updates(remote)
        if result:
            console.print(f"  [yellow]● Dostępna aktualizacja![/yellow]")
        else:
            console.print(f"  [green]● BDOS AI v{__version__} — wszystko aktualne.[/green]")
            console.print()
            console.print(f"  Bierzemy się do pracy?")
        console.print()
        return

    if regenerate:
        path = updater.regenerate_claude_md()
        console.print(f"  [green]OK: CLAUDE.md wygenerowany[/green]")
        report = updater.sync_skills_and_commands()
        base_s = len(report.get("base_skills", []))
        user_s = len(report.get("user_skills", []))
        user_c = len(report.get("user_commands", []))
        console.print(f"  [green]OK: Skille ({base_s} bazowych, {user_s} Twoich), komendy ({user_c} Twoich)[/green]")
        updater.regenerate_settings()
        console.print(f"  [green]OK: Hooki zaktualizowane[/green]")
        return

    if do_rollback:
        ok = updater.rollback()
        if ok:
            if updater.is_fork_mode():
                console.print("  [green]OK: Cofnięto ostatni merge (git revert).[/green]")
            else:
                console.print("  [green]OK: Przywrócono z backupu.[/green]")
        else:
            console.print("  [red]Brak backupu — nie ma czego przywracać.[/red]")
        return

    # Sprawdź czy jest aktualizacja
    from bdos import __version__
    console.print(f"  [bold]Sprawdzanie aktualizacji BDOS AI...[/bold]")
    console.print(f"  Twoja wersja: [cyan]v{__version__}[/cyan]")
    console.print()

    has_updates = updater.check_for_updates(remote)
    if not has_updates:
        console.print(f"  [green]● BDOS AI v{__version__} — wszystko aktualne.[/green]")
        console.print()
        console.print(f"  Bierzemy się do pracy?")
        console.print()
        return

    console.print(f"  [yellow]● Dostępna aktualizacja![/yellow]")
    console.print()

    # Sprawdź lokalne zmiany (nie w fork mode — fork_update ma własną logikę)
    if not updater.is_fork_mode():
        local_changes = updater.check_local_changes()
        if local_changes and not force:
            console.print("  [yellow]Masz lokalne zmiany w plikach core:[/yellow]")
            for f in local_changes:
                console.print(f"       {f}")
            console.print()
            console.print("  Aktualizacja nadpisze te pliki. Kopia zapasowa w _backup/.")
            console.print("  Kontynuować? Uruchom: [bold]bdos update --force[/bold]")
            return

    # Pełny update
    report = updater.full_update(remote=remote, force=force)

    # Fork-specific output
    if report.get("uncommitted_block"):
        console.print("  [red]✗ Masz niezapisane zmiany.[/red]")
        console.print()
        console.print("  Przed aktualizacją zapisz zmiany — wklej w terminal:")
        console.print("    [bold]git add -A && git commit -m \"Moje zmiany\"[/bold]")
        console.print()
        return

    if report.get("merge_status") == "wrong_branch":
        console.print("  [red]✗ Aktualizacja działa tylko na głównej gałęzi.[/red]")
        console.print()
        console.print("  Wklej w terminal:")
        console.print("    [bold]git checkout master[/bold]")
        console.print()
        return

    if report.get("merge_status") in ("blocked_credentials", "fetch_failed", "commit_failed"):
        for err in report.get("errors", []):
            console.print(f"  [red]✗ {err}[/red]")
        console.print()
        return

    if report.get("merge_status") == "up_to_date":
        console.print(f"  [green]● Wszystko aktualne — brak nowej wersji BDOS.[/green]")
        console.print()
        return

    if report.get("merge_status"):
        # Raport z aktualizacji
        ms = report["merge_status"]
        if ms == "clean":
            console.print(f"  [green]OK: Zaktualizowano bez problemów[/green]")
        elif ms == "conflicts":
            console.print(f"  [yellow]OK: Zaktualizowano — Twoje zmiany w core zostały nadpisane[/yellow]")

        if report.get("client_changes_overwritten"):
            n = len(report["client_changes_overwritten"])
            console.print()
            console.print(f"  [yellow]Nadpisano {n} Twoich plików w core nową wersją BDOS.[/yellow]")
            console.print("  [yellow]Szczegóły zapisane w: my/.overwritten_changes.diff[/yellow]")
            console.print("  [dim]Napisz do Claude'a: 'co zostało nadpisane w ostatnim update?'[/dim]")

        n_files = len(report.get("files_changed", []))
        if n_files:
            console.print(f"  [green]OK: {n_files} plików zaktualizowanych[/green]")

        if report.get("pip_install"):
            console.print(f"  [green]OK: Zależności: {report['pip_install']}[/green]")
        if report.get("regenerate"):
            console.print("  [green]OK: CLAUDE.md + skille przeregenerowane[/green]")
        if report.get("tests"):
            if report["tests"] == "OK":
                console.print("  [green]OK: Testy przeszły[/green]")
            else:
                console.print(f"  [yellow]Testy: {report['tests']}[/yellow]")

        console.print()
        return

    # Standard (non-fork) update report
    if report.get("backup"):
        console.print(f"  [green]OK: Backup → _backup/[/green]")
    if report.get("git_pull"):
        console.print(f"  [green]OK: Git pull: {report['git_pull']}[/green]")
    if report.get("pip_install"):
        console.print(f"  [green]OK: Zależności: {report['pip_install']}[/green]")
    if report.get("regenerate"):
        console.print("  [green]OK: CLAUDE.md przeregenerowany[/green]")
    if report.get("sync_commands"):
        synced = report["sync_commands"]
        total = (len(synced.get("base_skills", [])) + len(synced.get("user_skills", []))
                 + len(synced.get("base_commands", [])) + len(synced.get("user_commands", [])))
        console.print(f"  [green]OK: Skille i komendy zsynchronizowane ({total})[/green]")
    if report.get("config_updated"):
        console.print("  [green]OK: Konfiguracja zaktualizowana[/green]")
    if report.get("stash_pop_error"):
        console.print(f"\n  [yellow]{report['stash_pop_error']}[/yellow]")

    # Sprawdź pending intenty
    try:
        pending = updater.get_pending_intents()
        if pending:
            console.print(f"  [yellow]Intenty: {len(pending)} może wymagać ponownego wdrożenia.[/yellow]")
            console.print("  [dim]Przy następnej sesji Claude sprawdzi i zaproponuje re-aplikację.[/dim]")
    except Exception:
        pass

    console.print()


# --- PDF ---

@app.command()
def pdf(
    template: str = typer.Argument(help="Szablon: onboarding"),
    output: Optional[str] = typer.Option(None, "-o", "--output", help="Ścieżka do pliku PDF"),
):
    """Generuj PDF z szablonu BDOS.

    Szablony: onboarding (oba systemy), onboarding-windows, onboarding-mac
    """
    from bdos.integrations.pdf import generate_onboarding

    platform_map = {
        "onboarding": None,
        "onboarding-windows": "windows",
        "onboarding-mac": "mac",
    }

    if template not in platform_map:
        console.print(f"[red]Nieznany szablon: {template}[/red]")
        console.print(f"  Dostępne: {', '.join(platform_map.keys())}")
        return

    try:
        path = generate_onboarding(output_path=output, platform=platform_map[template])
        console.print(f"\n  [green]PDF wygenerowany:[/green] [bold]{path}[/bold]\n")
    except Exception as exc:
        console.print(f"[red]Błąd: {exc}[/red]")


def main():
    app()


if __name__ == "__main__":
    main()
