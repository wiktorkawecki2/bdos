# Wiedza ekspercka — Pisanie skryptów i zapytań

## Wzorzec connect() — OBOWIĄZKOWY

**ZAWSZE** zaczynaj skrypt od:

```python
import sys
sys.stdout.reconfigure(encoding='utf-8')

from bdos import connect
ctx = connect("alias-konta")
```

`connect()` daje obiekt `BdosContext` z polami:
- `ctx.client` — AdsClient (wrapper na Google Ads API)
- `ctx.engine` — QueryEngine (GAQL builder + cache)
- `ctx.store` — Store (SQLite: cache, snapshoty, logi)
- `ctx.account_learner` — AccountLearner (historia akcji per konto, wzorce, sugestie)
- `ctx.core_learner` — CoreLearner (uczenie się z błędów API, wzorce, fixy)
- `ctx.account` — obiekt konta (name, id, currency, rules, safety)
- `ctx.customer_id` — ID konta (string)
- `ctx.reg` — Registry (NIE `ctx.registry`!)

**NIGDY** nie pisz ręcznie importów `Registry`, `AdsClient`, `Store`. `connect()` eliminuje błędy z nazwami klas, kolejnością argumentów i encodingiem.

## QueryEngine — używaj zamiast surowego GAQL

**PREFEROWANE** — buduj zapytania przez engine:

```python
result = ctx.engine.execute(
    entity="campaigns",          # nazwa z SCHEMA
    metrics=["cost", "clicks", "conversions", "conv_value"],
    filters=["cost > 100", "status = ENABLED"],
    days=30,
    sort="cost desc",
    limit=20,
)
for row in result.data:          # ← .data, NIE sam result!
    print(row["name"], row["cost"], row["clicks"])
```

Engine automatycznie:
- Tłumaczy nazwy pól na GAQL (cost → metrics.cost_micros)
- Konwertuje micros na walutę
- Konwertuje enumy na stringi
- Dodaje derived metrics (ROAS, CPA, CPC, Conv.Rate)
- Cachuje wyniki

### SCHEMA — encje QueryEngine

Używaj `engine.execute(entity=..., metrics=[...], filters=[...], days=N)` zamiast surowego GAQL.

| Encja | Pola | Metryki |
|-------|------|---------|
| campaigns | name, status, type, bid_strategy, budget, target_cpa, target_roas | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa, search_impr_share, search_lost_is_budget, search_lost_is_rank |
| adgroups | name, status, campaign, type | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa |
| keywords | keyword, match_type, quality_score, status, campaign, adgroup | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa |
| search_terms | term, campaign, adgroup, status | impressions, clicks, cost, conversions, conv_value |
| ads | ad_id, ad_type, status, strength, campaign, adgroup | impressions, clicks, cost, conversions, ctr |
| pmax_search_terms | term, campaign, campaign_type | impressions, clicks, cost, conversions, conv_value |
| geo_performance | campaign, campaign_type, campaign_status, country_id, location_type | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc |
| user_locations | campaign, campaign_type, campaign_status, country_id, targeting_location | impressions, clicks, cost, conversions, conv_value |
| location_targeting | campaign, campaign_type, geo_target, bid_modifier, negative | _(brak — bez dat)_ |
| proximity | campaign, campaign_type, city, postal_code, radius, radius_units, negative | _(brak — bez dat)_ |
| geo_settings | name, status, type, positive_geo_type, negative_geo_type | _(brak — bez dat)_ |
| change_history | campaign, change_time, resource_type, operation, resource_name, changed_resource, changed_fields, new_resource, old_resource, user_email, client_type | _(brak — bez dat)_ |

**Derived metrics** (dodawane automatycznie): roas, conv_rate, cpc

## Surowy GAQL — kiedy musisz

Jeśli engine nie obsługuje danego zasobu, użyj `client.query()`:

```python
gaql = """SELECT campaign.name, metrics.clicks, metrics.cost_micros
FROM campaign
WHERE campaign.status = 'ENABLED'
  AND segments.date BETWEEN '2026-02-01' AND '2026-02-20'"""
rows = ctx.client.query(gaql)
```

**Zwraca krótkie klucze**: `cost` (nie `metrics.cost_micros`), `name` (nie `campaign.name`). Micros i enumy konwertowane automatycznie.

**WYJĄTEK**: `average_cpc` nadal w micros — dziel przez 1_000_000.

## GAQL — pułapki

| Problem | Rozwiązanie |
|---------|------------|
| `OR` w WHERE | Nie obsługiwane — zrób osobne zapytania |
| `!=` w WHERE | Nie obsługiwane — użyj `NOT IN` lub osobnych filtrów |
| Pole w WHERE ale nie w SELECT | **MUSI** być w obu — GaqlValidator rzuci błąd |
| Konwersje | ZAWSZE `metrics.conversions_by_conversion_date` (wymaga `segments.date`) |
| Wartość konwersji | ZAWSZE `metrics.conversions_value_by_conversion_date` |
| Enumy w filtrach | UPPERCASE w apostrofach: `campaign.status = 'ENABLED'` |

## Obiekty zwracane — API

**WAŻNE**: Używaj DOKŁADNIE tych nazw atrybutów. NIE zgaduj — każdy błąd = crash.

### QueryResult (z engine.execute())
```
.data: list[dict]      # ← TO iterujesz, NIE sam QueryResult!
.gaql: str             # zapytanie GAQL
.row_count: int
.from_cache: bool
.execution_ms: int
.account_id: str
.date_range: tuple[str, str]
```
Przykład: `result = engine.execute(...); for row in result.data:`

### DiagnosticReport (z RuleEngine.run())
```
.account_name: str
.account_id: str
.findings: list[Finding]
.queries_executed: int
.execution_ms: int
.period: str           # ← NIE .days!
.high: list[Finding]   # property: severity == "high"
.medium: list[Finding] # property: severity == "medium"
.low: list[Finding]    # property: severity == "low"
.summary: dict         # {"total_issues", "high_count", "medium_count", "low_count"}
```

### Finding
```
.rule_name: str
.severity: str         # "high" / "medium" / "low"
.entity_type: str
.entity_name: str
.message: str
.raw_data: dict        # ← NIE .data!
```

## Windows — encoding

**KAŻDY** skrypt musi zaczynać się od:
```python
import sys
sys.stdout.reconfigure(encoding='utf-8')
```

Uruchamiaj z: `PYTHONIOENCODING=utf-8 python -c "..."`

Bez tego polskie znaki (ą, ę, ź) crashują skrypt na Windows.

## Pułapki — PRZECZYTAJ ZANIM NAPISZESZ SKRYPT

Te błędy się powtarzają. **Każdy z nich = crash lub złe wyniki**:

### API i obiekty
- `engine.execute()` zwraca `QueryResult` — iteruj po `.data`, NIE po samym obiekcie
- `client.query()` zwraca **krótkie klucze** (`cost`, `name`, `clicks`) NIE gaql (`metrics.cost_micros`). Micros i enumy konwertowane automatycznie
- **WYJĄTEK**: `average_cpc` nadal w micros — dziel przez 1_000_000
- `Finding.raw_data` NIE `Finding.data`
- `DiagnosticReport.period` NIE `DiagnosticReport.days`
- `BdosContext` pole to `ctx.reg` NIE `ctx.registry`. Pola: ctx.client, ctx.engine, ctx.store, ctx.account_learner (AccountLearner), ctx.core_learner (CoreLearner), ctx.reg, ctx.account
- `Registry()` properties to NIE metody — pisz `reg.xyz` NIE `reg.xyz()`
- Klasa to `AdsClient` NIE `GoogleAdsClient`

### GAQL
- **GAQL nie obsługuje OR** — trzeba osobne zapytania
- **GAQL nie obsługuje !=** — użyj NOT IN lub osobnych filtrów
- **Pole w WHERE musi być też w SELECT** — inaczej GaqlValidator rzuci błąd
- **ZAWSZE** konwersje by conversion time: `metrics.conversions_by_conversion_date` i `metrics.conversions_value_by_conversion_date` (wymaga `segments.date`). `engine.execute()` z `days=N` robi to automatycznie — ale przy surowym GAQL (`client.query()`) musisz dodać `segments.date` ręcznie

### Ad-hoc skrypty
- **ZAWSZE** `from bdos import connect; ctx = connect("alias")` — NIGDY ręczne importy Registry/AdsClient/Store
- **ZAWSZE** na Windows: `import sys; sys.stdout.reconfigure(encoding='utf-8')` na początku skryptu
- **ZAWSZE** uruchamiaj z `PYTHONIOENCODING=utf-8`
- Python: `!=` nie `\!=`
- **NIE wymyślaj testowych ID** — pytaj użytkownika o prawdziwe
- **Aliasy kont — NIE zgaduj separatora!** Mogą być myślniki (`firma-pl`) LUB kropki (`firma.sk`). Gdy użytkownik poda "firma sk" — sprawdź `Registry().aliases()` zanim użyjesz aliasu

### Dane i metryki
- **ZAWSZE filtruj po status = ENABLED** — wyłączone/wstrzymane nie mają sensu
- **Pobieraj TYLKO dane z wydatkami > 0** w danym okresie
- **Sortuj od największych wydatków** — najważniejsze na górze
- **ZAWSZE prezentuj w tabelkach** z wartością konwersji (conv_value)
- **Nad każdą tabelką z danymi** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*
- **ROAS** — format procentowy (551% nie 5.51x). Pisz "Conv.Rate" nie "CR"
- **NIE pokazuj aliasów** użytkownikom — pokazuj nazwę konta
- **Historia zmian** — `engine.changes_by_label(label)` pobiera zmiany z Google Ads po etykiecie
