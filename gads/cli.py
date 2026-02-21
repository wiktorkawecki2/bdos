"""CLI — komendy gads."""

import json
from typing import Optional

import typer
from rich.console import Console

from gads import connect, GadsContext
from gads.core.formatter import Formatter
from gads.core.registry import Registry
from gads.core.store import Store

app = typer.Typer(name="gads", help="Zarządzanie Google Ads", no_args_is_help=True)
console = Console()
formatter = Formatter()


def _get_ctx(alias: str) -> GadsContext:
    """Załaduj kontekst konta (connect wrapper dla CLI)."""
    return connect(alias)


def _check_stale():
    """Jednolinijkowe ostrzeżenie jeśli pliki w my/ nowsze niż CLAUDE.md."""
    try:
        from update import check_stale_files
        if check_stale_files():
            console.print("  [yellow]Masz nowe pliki w my/ — odpal: gads update --regenerate[/yellow]")
    except Exception:
        pass


# --- Konta ---

@app.command()
def accounts():
    """Lista kont."""
    registry = Registry()
    accs = registry.all()
    if not accs:
        console.print("[yellow]Brak kont. Dodaj: gads init <alias>[/yellow]")
        return
    for a in accs:
        console.print(f"  [bold]{a.alias}[/bold]  {a.name}  ({a.id})  {a.currency}  "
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

    gads_dir = Path.home() / ".gads"
    cred_path = gads_dir / "credentials.yaml"

    # Walidacja --add
    if add and add != "sheets":
        console.print(f"[red]Nieznany scope: {add}. Dostępne: sheets[/red]")
        return

    # Scope'y — zawsze Ads, Sheets gdy --add sheets lub pełna autoryzacja
    if add == "sheets":
        scopes = [SCOPE_ADS, SCOPE_SHEETS]
        console.print("\n[bold]Dodaję uprawnienie Google Sheets[/bold]")
        console.print("Nowy token będzie miał dostęp do Google Ads + Google Sheets\n")
    else:
        scopes = [SCOPE_ADS, SCOPE_SHEETS]
        console.print("\n[bold]Autoryzacja Google Ads + Google Sheets[/bold]\n")

    # Credentials — TYLKO z pliku, nigdy nie pytamy w terminalu
    if not cred_path.exists():
        console.print(f"[red]Brak pliku {cred_path}[/red]")
        console.print(f"\nUzupełnij plik credentials ręcznie:")
        console.print(f"  1. Skopiuj [bold]examples/credentials.yaml[/bold] do [bold]{cred_path}[/bold]")
        console.print(f"  2. Otwórz w edytorze tekstu i wpisz swoje dane")
        console.print(f"  3. Zapisz i uruchom [bold]gads auth[/bold] ponownie")
        return

    with open(cred_path) as f:
        existing = yaml.safe_load(f) or {}
    client_id = existing.get("client_id", "")
    client_secret = existing.get("client_secret", "")
    developer_token = existing.get("developer_token", "")
    mcc_id = existing.get("mcc_id", "")

    if not client_id or not client_secret or client_id.startswith("YOUR_"):
        console.print(f"[red]Brak lub niezupełnione dane w {cred_path}[/red]")
        console.print(f"\nOtwórz plik w edytorze tekstu i uzupełnij: client_id, client_secret, developer_token")
        console.print(f"Potem uruchom [bold]gads auth[/bold] ponownie")
        return

    console.print(f"Używam danych z [bold]{cred_path}[/bold]")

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
        console.print("[red]Nie otrzymano refresh tokena. Spróbuj ponownie z gads auth.[/red]")
        return

    # Zapis
    gads_dir.mkdir(parents=True, exist_ok=True)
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

    console.print(f"\n[green]OK: Autoryzacja zakończona![/green]")
    console.print(f"  Token zapisany: [bold]{cred_path}[/bold]")
    console.print(f"  Uprawnienia: Google Ads + Google Sheets")
    console.print(f"\n[yellow]WAŻNE: Plik {cred_path} zawiera klucze dostępu do Twoich kont Google Ads.[/yellow]")
    console.print(f"[yellow]Nie udostępniaj tego pliku nikomu i nie kopiuj go w niezabezpieczone miejsca.[/yellow]")

    if not add:
        console.print("\nNastępny krok: [bold]gads init <ID_konta>[/bold]")


@app.command()
def setup():
    """Kreator konfiguracji credentials (ręczny — preferuj gads auth)."""
    from pathlib import Path
    import yaml

    gads_dir = Path.home() / ".gads"
    gads_dir.mkdir(exist_ok=True)
    cred_path = gads_dir / "credentials.yaml"

    if cred_path.exists():
        console.print(f"[yellow]Plik {cred_path} już istnieje.[/yellow]")
        if not typer.confirm("Nadpisać?"):
            return

    console.print("\n[bold]Ręczna konfiguracja Google Ads API[/bold]")
    console.print("[dim]Szybsza opcja: gads auth — autoryzacja przez przeglądarkę[/dim]\n")

    client_id = typer.prompt("Client ID")
    client_secret = typer.prompt("Client Secret")
    developer_token = typer.prompt("Developer Token")
    refresh_token = typer.prompt("Refresh Token")
    mcc_id = typer.prompt("MCC ID (opcjonalnie, Enter żeby pominąć)", default="")

    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
    }
    if mcc_id:
        data["mcc_id"] = mcc_id

    with open(cred_path, "w") as f:
        yaml.dump(data, f, default_flow_style=False)

    console.print(f"\n[green]OK: Zapisano: {cred_path}[/green]")
    console.print("Teraz dodaj konto: [bold]gads init <alias>[/bold]")


@app.command()
def init(account_id: str):
    """Dodaj konto — pobierz dane i zaproponuj reguły."""
    from gads.core.onboarding import onboard_single

    registry = Registry()

    console.print(f"\n[bold]Pobieram dane konta {account_id}...[/bold]")
    result = onboard_single(account_id, registry.credentials)

    if result.error:
        console.print(f"[yellow]Nie udało się pobrać danych: {result.error}[/yellow]")
        console.print("Tworzę konto z domyślnymi regułami.\n")
    else:
        m = result.metrics
        console.print(f"\n  Nazwa:    {m.name}")
        console.print(f"  Waluta:   {m.currency}")
        console.print(f"  Kampanii: {m.campaigns_count}")
        console.print(f"  Mediana CPA:  {m.med_cpa:,.2f} {m.currency}")
        console.print(f"  Mediana ROAS: {m.med_roas:.2f}")
        console.print(f"  Mediana CPC:  {m.med_cpc:,.2f} {m.currency}")

    console.print(f"\n[bold]Alias: {result.alias}[/bold]")
    console.print("\n[bold]Proponowane reguły:[/bold]")
    for i, r in enumerate(result.rules, 1):
        console.print(f"  {i}. {r['severity'].upper()}: {r['name']} — {r['condition']}")

    if typer.confirm("\nZaakceptować?", default=True):
        registry.save_account(result.alias, result.account_data)
        console.print(f"\n[green]OK: Konto '{result.alias}' zapisane.[/green]")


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
    from gads.engine.rule_engine import RuleEngine

    if alias == "all":
        registry = Registry()
        store = Store()
        for acc in registry.all():
            console.print(f"\n[bold]═══ {acc.name} ({acc.alias}) ═══[/bold]")
            _run_diagnose(acc.alias, days, severity)
        return

    _run_diagnose(alias, days, severity)


def _run_diagnose(alias: str, days: int | None, severity: str | None):
    from gads.engine.rule_engine import RuleEngine
    ctx = _get_ctx(alias)
    rule_engine = RuleEngine(engine=ctx.engine, store=ctx.store)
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
    # ROAS
    if agg.get("cost", 0) > 0:
        agg["roas"] = round(agg.get("conv_value", 0) / agg["cost"], 2)
    return agg


# --- Operacje ---

@app.command()
def op(
    alias: str,
    operation: str,
    args: list[str] = typer.Argument(None),
    yes: bool = typer.Option(False, "--yes", "-y", help="Potwierdź operację"),
):
    """Operacje na koncie (domyślnie podgląd)."""
    from gads.engine.operator import Operator

    ctx = _get_ctx(alias)
    operator = Operator(client=ctx.client, engine=ctx.engine, store=ctx.store)

    if operation == "budget" and args and len(args) >= 2:
        campaign = args[0]
        amount = float(args[1])
        result = operator.set_budget(campaign, amount, confirm=yes)

    elif operation == "pause" and args:
        result = operator.pause("campaign", args[0], confirm=yes)

    elif operation == "enable" and args:
        result = operator.enable("campaign", args[0], confirm=yes)

    elif operation == "add-negatives" and args:
        keywords = args[0].split(",")
        level = args[1] if len(args) > 1 else "account"
        campaign = args[2] if len(args) > 2 else None
        result = operator.add_negatives(keywords, level, campaign, confirm=yes)

    else:
        console.print("[red]Nieznana operacja. Dostępne: budget, pause, enable, add-negatives[/red]")
        return

    console.print(formatter.op_for_cli(result))
    if not result.executed and not result.error:
        console.print(f"[dim]Potwierdź: gads op {alias} {operation} {' '.join(args or [])} --yes[/dim]")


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


# --- Log ---

@app.command()
def log(
    alias: Optional[str] = typer.Argument(None),
    last: int = typer.Option(20, help="Ile wpisów"),
    action: Optional[str] = typer.Option(None, help="Filtruj: query, mutate"),
):
    """Historia operacji."""
    store = Store()
    registry = Registry()
    account_id = None
    if alias:
        account_id = registry.get(alias).id

    entries = store.log_list(account_id=account_id, action=action, limit=last)
    if not entries:
        console.print("[dim]Brak operacji.[/dim]")
        return

    for e in entries:
        err = f" [red]ERR: {e['error']}[/red]" if e.get("error") else ""
        ms = f" {e['duration_ms']}ms" if e.get("duration_ms") else ""
        console.print(f"  #{e['id']} {e['created_at']} [{e['action']}] "
                       f"{e['detail'][:60]}{ms}{err}")


# --- Cache ---

@app.command()
def cache(
    action: str = typer.Argument("stats", help="stats lub clear"),
    alias: Optional[str] = typer.Argument(None),
):
    """Zarządzanie cache."""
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
    from update import list_all_skills_and_commands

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
        console.print("  [dim]Brak skilli i komend. Uruchom: gads update --regenerate[/dim]")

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
    """Aktualizacja GADS — core, CLAUDE.md, komendy."""
    import update as updater

    console.print()

    if check:
        result = updater.check_for_updates(remote)
        if result:
            console.print(f"  [yellow]{result}[/yellow]")
            console.print("  Uruchom: [bold]gads update[/bold]")
        else:
            console.print("  [green]Masz najnowszą wersję.[/green]")
        return

    if regenerate:
        path = updater.regenerate_claude_md()
        console.print(f"  [green]OK: CLAUDE.md wygenerowany[/green]")
        report = updater.sync_skills_and_commands()
        base_s = len(report.get("base_skills", []))
        user_s = len(report.get("user_skills", []))
        user_c = len(report.get("user_commands", []))
        console.print(f"  [green]OK: Skille ({base_s} bazowych, {user_s} Twoich), komendy ({user_c} Twoich)[/green]")
        return

    if do_rollback:
        ok = updater.rollback()
        if ok:
            console.print("  [green]OK: Przywrócono z backupu.[/green]")
        else:
            console.print("  [red]Brak backupu — nie ma czego przywracać.[/red]")
        return

    # Pełny update
    console.print("  [bold]GADS — Aktualizacja[/bold]")
    console.print("  " + "=" * 36)
    console.print()

    # Migracja jeśli potrzebna
    cfg = updater.load_config()
    if not cfg.get("migrated", False):
        console.print("  Wykryto pierwszą aktualizację — migracja...")
        report = updater.migrate()
        if report.get("my_created"):
            console.print("  [green]OK: Utworzono katalog my/ (Twoja przestrzeń)[/green]")
        if report.get("commands_migrated"):
            console.print("  [green]OK: Przeniesiono komendy:[/green]")
            for c in report["commands_migrated"]:
                console.print(f"       {c}")
        if report.get("claude_backed_up"):
            console.print("  [green]OK: Stary CLAUDE.md → my/CLAUDE_backup.md[/green]")
        console.print()

    # Sprawdź lokalne zmiany
    local_changes = updater.check_local_changes()
    if local_changes and not force:
        console.print("  [yellow]Masz lokalne zmiany w plikach core:[/yellow]")
        for f in local_changes:
            console.print(f"       {f}")
        console.print()
        console.print("  Aktualizacja nadpisze te pliki. Kopia zapasowa w _backup/.")
        console.print("  Kontynuować? Uruchom: [bold]gads update --force[/bold]")
        return

    # Pełny update
    report = updater.full_update(remote=remote, force=force)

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

    console.print()


def main():
    app()


if __name__ == "__main__":
    main()
