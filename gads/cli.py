"""CLI — komendy gads."""

import json
from typing import Optional

import typer
from rich.console import Console

from gads.core.formatter import Formatter
from gads.core.registry import Registry
from gads.core.store import Store

app = typer.Typer(name="gads", help="Zarządzanie Google Ads", no_args_is_help=True)
console = Console()
formatter = Formatter()


def _get_deps(alias: str | None = None):
    """Ładuje registry, store, i opcjonalnie client+engine dla konta."""
    registry = Registry()
    store = Store()

    if alias is None:
        return registry, store, None, None, None

    from gads.core.client import AdsClient
    from gads.engine.query_engine import QueryEngine

    account = registry.get(alias)
    client = AdsClient(account=account, credentials=registry.credentials, store=store)
    engine = QueryEngine(client=client, store=store)
    return registry, store, account, client, engine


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
def setup():
    """Kreator konfiguracji credentials."""
    from pathlib import Path
    import yaml

    gads_dir = Path.home() / ".gads"
    gads_dir.mkdir(exist_ok=True)
    cred_path = gads_dir / "credentials.yaml"

    if cred_path.exists():
        console.print(f"[yellow]Plik {cred_path} już istnieje.[/yellow]")
        if not typer.confirm("Nadpisać?"):
            return

    console.print("\n[bold]Konfiguracja Google Ads API[/bold]\n")
    console.print("Potrzebujesz: Google Cloud Project z włączonym Google Ads API")
    console.print("Instrukcja: https://developers.google.com/google-ads/api/docs/first-call/overview\n")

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

    console.print(f"\n[green]✓ Zapisano: {cred_path}[/green]")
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
        console.print(f"\n[green]✓ Konto '{result.alias}' zapisane.[/green]")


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
    _, store, account, client, engine = _get_deps(alias)

    metrics_list = metrics.split(",") if metrics else None
    result = engine.execute(
        entity=entity, metrics=metrics_list, filters=filters,
        segment_by=segment, sort=sort, limit=limit, days=days,
    )
    console.print(formatter.query_for_cli(result))


@app.command()
def raw(alias: str, gaql: str):
    """Surowe zapytanie GAQL."""
    _, store, account, client, engine = _get_deps(alias)
    data = client.query(gaql)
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
    _, store, account, client, engine = _get_deps(alias)
    rule_engine = RuleEngine(engine=engine, store=store)
    report = rule_engine.run(account, days=days)

    if severity:
        report.findings = [f for f in report.findings if f.severity == severity]

    console.print(formatter.diagnostic_for_cli(report))


@app.command()
def compare(
    alias: str,
    period: str = typer.Option("week", help="Okres: week, month"),
):
    """Porównanie z poprzednim okresem."""
    _, store, account, client, engine = _get_deps(alias)

    days = 7 if period == "week" else 30

    current = engine.execute(entity="campaigns", metrics=["cost", "conversions",
                             "conv_value", "cpa", "ctr"], days=days)
    # Agreguj
    cur_agg = _aggregate(current.data)

    # Poprzedni okres
    from datetime import datetime, timedelta
    end = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=days * 2)).strftime("%Y-%m-%d")

    prev = engine.execute(entity="campaigns", metrics=["cost", "conversions",
                          "conv_value", "cpa", "ctr"],
                          date_from=start, date_to=end)
    prev_agg = _aggregate(prev.data)

    text = formatter.compare_for_text(account.name, cur_agg, prev_agg,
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

    _, store, account, client, engine = _get_deps(alias)
    operator = Operator(client=client, engine=engine, store=store)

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
        console.print("[green]✓ Cache wyczyszczony.[/green]")


def main():
    app()


if __name__ == "__main__":
    main()
