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

### Encje dostępne w SCHEMA

| Encja | Co zawiera | Pola kluczowe |
|-------|-----------|---------------|
| campaigns | Kampanie | name, status, type, bid_strategy, budget, target_cpa, target_roas |
| adgroups | Grupy reklam | name, status, campaign, type |
| keywords | Słowa kluczowe | keyword, match_type, quality_score, status |
| search_terms | Frazy wyszukiwania | term, campaign, adgroup, status |
| ads | Reklamy | ad_id, ad_type, status, strength |
| pmax_search_terms | Frazy PMax | term, campaign, campaign_type |
| geo_performance | Wyniki geograficzne | campaign, country_id, location_type |
| user_locations | Lokalizacje użytkowników | campaign, country_id, targeting_location |
| location_targeting | Targetowanie lokalizacji | campaign, geo_target, bid_modifier (bez dat!) |
| proximity | Targetowanie bliskości | campaign, city, radius (bez dat!) |
| geo_settings | Ustawienia geo kampanii | name, positive_geo_type, negative_geo_type (bez dat!) |
| change_history | Historia zmian | campaign, change_time, resource_type, operation (bez dat!) |

### Metryki dostępne

cost, clicks, impressions, conversions, conv_value, ctr, avg_cpc, cpa, search_impr_share, search_lost_is_budget, search_lost_is_rank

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

### QueryResult (z engine.execute())
```
.data: list[dict]      # ← iteruj PO TYM
.gaql: str
.row_count: int
.from_cache: bool
```

### DiagnosticReport (z RuleEngine.run())
```
.findings: list[Finding]
.period: str            # ← NIE .days!
.high / .medium / .low  # properties filtrujące po severity
.summary: dict          # total_issues, high_count, medium_count, low_count
```

### Finding
```
.rule_name: str
.severity: str          # "high" / "medium" / "low"
.entity_type: str
.entity_name: str
.message: str
.raw_data: dict         # ← NIE .data!
```

## Windows — encoding

**KAŻDY** skrypt musi zaczynać się od:
```python
import sys
sys.stdout.reconfigure(encoding='utf-8')
```

Uruchamiaj z: `PYTHONIOENCODING=utf-8 python -c "..."`

Bez tego polskie znaki (ą, ę, ź) crashują skrypt na Windows.
