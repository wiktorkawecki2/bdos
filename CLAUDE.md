# GADS — Google Ads Management System

CLI + MCP do zarządzania kontami Google Ads. Python 3.12+.

## Dla kogo

Produkt dla specjalistów Google Ads, właścicieli agencji reklamowych i e-commerce managerów. Użytkownicy znają Google Ads, nie muszą znać Pythona. Wszelkie komunikaty, warningi i instrukcje — pisać zrozumiałym językiem branży reklamowej, bez żargonu programistycznego.

## Struktura

```
gads/
├── cli.py                  # Typer CLI
├── core/
│   ├── client.py           # Google Ads API wrapper (google-ads lib)
│   ├── store.py            # SQLite: cache, snapshoty, op_log
│   ├── registry.py         # Wczytuje konta z ~/.gads/accounts.yaml
│   └── formatter.py        # Wyniki → tekst (max 30 linii)
├── engine/
│   ├── query_engine.py     # Dynamiczny GAQL builder (SCHEMA + build + execute)
│   ├── rule_engine.py      # Reguły diagnostyczne z YAML konta
│   └── operator.py         # Mutacje z dry-run, safety, logami
└── integrations/
    ├── mcp_server.py       # 3 narzędzia: gads, gads_op, gads_sql
    └── notify.py           # Slack webhook, email
```

## Zależności

google-ads, typer, pydantic, pandas, pyyaml, rich, mcp

## Konfiguracja użytkownika (~/.gads/)

credentials.yaml — OAuth do Google Ads API
accounts.yaml — wszystkie konta z regułami w jednym pliku
store.db — auto-tworzone

## Moduły — co robi każdy

**client.py**: wrapper na google-ads-python. query(gaql) → list[dict]. Konwertuje micros→waluta, enum→string. Retry przy rate limit. Loguje do store.

**store.py**: SQLite z 3 tabelami: query_cache (hash klucz, zlib data, TTL), metric_snapshots (dzienne metryki per kampania), op_log (każda operacja). Metoda sql() do surowych zapytań.

**registry.py**: wczytuje ~/.gads/accounts.yaml, zwraca listę kont. Pydantic model: name, id, currency, rules[], safety{}.

**query_engine.py**: słownik SCHEMA definiuje encje (campaigns, keywords, search_terms, ads, adgroups, geo_performance, user_locations, location_targeting, proximity, geo_settings) z ich polami i metrykami Google Ads API. build(entity, metrics, filters, days, sort, limit) → GAQL string. Filtr "cost > 100" → "metrics.cost_micros > 100000000". execute() = build + client.query + cache. Encje z `no_date_range: True` (np. location_targeting, proximity) pomijają zakres dat. Encje z `base_filters` automatycznie dodają WHERE (np. campaign_criterion.type = 'LOCATION').

**rule_engine.py**: wczytuje reguły z YAML konta. Grupuje po entity — jedno zapytanie API per entity. Parsuje warunki: "cpa > 150 AND cost > 500". Dla compare: previous_period — liczy delty ze snapshotów. Wynik: DiagnosticReport z findings (severity, message, dane).

**operator.py**: set_budget, pause, enable, add_negatives, set_bid, create_rsa. Domyślnie dry-run (preview). Snapshot przed zmianą. Limity z safety w YAML konta. Loguje do op_log.

**formatter.py**: for_mcp() max 30 linii. for_cli() z kolorami (rich). Nigdy surowe tabele.

**mcp_server.py**: 3 narzędzia — gads(account, action, params) do odczytu, gads_op(account, operation, params, confirm) do zmian, gads_sql(query) do SQLite.

## CLI

gads accounts | query | diagnose | compare | op | init | rules | log | cache | setup

## Konwencje

Type hints. Pydantic do YAML. Dataclasses na wyniki. Dependency injection. Pytest + fixtures w tests/fixtures/.
