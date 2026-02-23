---
description: Use when user asks about account health, performance, diagnostics, or wants to check how a Google Ads account is doing
---

Diagnostyka konta Google Ads — sprawdź co się dzieje, znajdź problemy, daj rekomendacje.

## Zasady analizy kampanii

1. **ZAWSZE filtruj po `campaign.status = 'ENABLED'`** — wyłączone kampanie nie mają sensu
2. Alternatywnie: kampanie z kliknięciami w ostatnim czasie
3. **Zakres dat: zawsze do WCZORAJ** — dane z dzisiaj są niekompletne, pomijamy. "Ostatnie N dni" = N dni wstecz od wczoraj. BETWEEN jest inclusive, więc: `end = today - 1 dzień`, `start = end - N dni` (np. "ostatnie 31 dni" gdy dziś 18.02 → 2026-01-17 — 2026-02-17)
4. `PRESENCE` = prawidłowe ustawienie geo dla biznesów lokalnych
4. `PRESENCE_OR_INTEREST` = złe dla lokalnych (wyświetla się ludziom szukającym O mieście, nie w nim)

## Gdzie szukać lokalizacji per typ kampanii

| Typ kampanii | Lokalizacje w | Zasób API |
|---|---|---|
| Search | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| Display | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| Video | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| PMax | campaign level | `campaign_criterion` type=LOCATION |
| **Demand Gen** | **ad group level** | **`ad_group_criterion` type=LOCATION** |

Demand Gen NIE trzyma lokalizacji w `campaign_criterion` — zawsze sprawdzaj `ad_group_criterion`.
Jeśli Demand Gen używa promienia (radius/proximity) — to jest na poziomie kampanii.

## Enum: PositiveGeoTargetType

| Wartość | Nazwa | Znaczenie |
|---|---|---|
| 5 | PRESENCE_OR_INTEREST | Ludzie w lokalizacji LUB zainteresowani nią — **źle dla lokalnych** |
| 6 | SEARCH_INTEREST | Tylko ludzie szukający o lokalizacji — **najgorsze dla lokalnych** |
| 7 | PRESENCE | Tylko ludzie fizycznie w lokalizacji — **dobrze dla lokalnych** |

## Enum: NegativeGeoTargetType

| Wartość | Nazwa |
|---|---|
| 4 | PRESENCE_OR_INTEREST |
| 5 | PRESENCE |

## Enum: CriterionType (najczęstsze)

| Wartość | Typ |
|---|---|
| 2 | KEYWORD |
| 3 | LOCATION |
| 4 | PROXIMITY |
| 6 | GENDER |
| 10 | USER_INTEREST |
| 12 | INCOME_RANGE |
| 13 | PARENTAL_STATUS |
| 24 | CUSTOM_AUDIENCE |
| 34 | LOCATION_GROUP |
| 35 | AUDIENCE |

## Enum: BiddingStrategyType

| Wartość | Nazwa |
|---|---|
| 2 | ENHANCED_CPC |
| 3 | MANUAL_CPC |
| 4 | MANUAL_CPM |
| 6 | TARGET_CPA |
| 8 | TARGET_ROAS |
| 9 | MAXIMIZE_CLICKS |
| 10 | MAXIMIZE_CONVERSIONS |
| 11 | MAXIMIZE_CONVERSION_VALUE |
| 13 | MANUAL_CPV |
| 15 | TARGET_IMPRESSION_SHARE |

## Enum: AdvertisingChannelType

| Wartość | Typ |
|---|---|
| 2 | SEARCH |
| 3 | DISPLAY |
| 4 | SHOPPING |
| 6 | VIDEO |
| 10 | PERFORMANCE_MAX |
| 14 | DEMAND_GEN |

## PMax — mapowanie kanałów

PMax nie ma osobnych kampanii per kanał — trzeba rozdzielić po `segments.ad_network_type` + `segments.ad_using_product_data`.

### Query: kanały kampanii PMax

```sql
SELECT
  campaign.id,
  campaign.name,
  segments.ad_network_type,
  segments.ad_using_product_data,
  metrics.cost_micros,
  metrics.clicks,
  metrics.conversions,
  metrics.conversions_value
FROM campaign
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND metrics.cost_micros > 0
  AND segments.date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'
```

### Logika mapowania kanałów

| ad_network_type | ad_using_product_data | Kanał |
|---|---|---|
| SEARCH | true | **Shopping** |
| SEARCH | false | **Search** |
| SEARCH_PARTNERS | true | **Shopping** |
| SEARCH_PARTNERS | false | **Search Partners** |
| CONTENT | true | **Dynamic Remarketing** |
| CONTENT | false | **Display** |
| YOUTUBE | — | **YouTube** |
| GMAIL | — | **Gmail** |
| DISCOVER | — | **Discover** |

**Kluczowe:** pole `segments.ad_using_product_data` rozróżnia Shopping vs Search i Dynamic Remarketing vs Display.

### Query: landing pages PMax

```sql
SELECT
  campaign.id,
  campaign.name,
  campaign.advertising_channel_type,
  segments.ad_network_type,
  landing_page_view.unexpanded_final_url,
  metrics.cost_micros,
  metrics.clicks,
  metrics.conversions,
  metrics.conversions_value
FROM landing_page_view
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND metrics.clicks > 0
  AND segments.date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'
```

### PMax — Engaged-View Conversions (Ad Event Type)

Segment `segments.conversion_attribution_event_type` pokazuje jak konwersja została przypisana:

| Wartość | Nazwa | Znaczenie |
|---|---|---|
| 0 | UNSPECIFIED | — |
| 1 | UNKNOWN | Standardowe konwersje po kliknięciu (API zwraca "unknown" zamiast "interaction") |
| 2 | IMPRESSION | View-through: zobaczył reklamę, nie kliknął, skonwertował |
| 3 | INTERACTION | Kliknięcie (w praktyce API zwraca 1/unknown) |
| 4 | ENGAGED_VIEW | Obejrzał 10s+ wideo, nie kliknął, skonwertował |

```sql
SELECT
  campaign.id,
  campaign.name,
  segments.conversion_attribution_event_type,
  metrics.all_conversions,
  metrics.all_conversions_value
FROM campaign
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND campaign.status = 'ENABLED'
  AND metrics.all_conversions > 0
  AND segments.date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'
```

**Ograniczenia:**
- `metrics.cost_micros` jest **niekompatybilny** z tym segmentem — nie można go dodać do SELECT/WHERE
- Używaj `metrics.all_conversions` / `metrics.all_conversions_value` (nie `metrics.conversions`)

**Interpretacja:**
- Wysoki % engaged_view = kampania generuje dużo konwersji z YouTube (obejrzenie 10s+)
- Wysoki % impression = konwersje view-through (display/video)
- Warto monitorować gdy kampania PMax ma dużo YouTube — engaged-view mogą zawyżać liczbę konwersji

## PMax — Search terms (campaign_search_term_view)

```sql
SELECT
  campaign_search_term_view.search_term,
  campaign.name,
  metrics.impressions, metrics.clicks,
  metrics.cost_micros, metrics.conversions,
  metrics.conversions_value
FROM campaign_search_term_view
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND segments.date DURING LAST_30_DAYS
  AND metrics.impressions > 0
ORDER BY metrics.conversions_value DESC
```

## Rozpoznawanie kampanii brandowych

Kampanię Brand rozpoznajemy wieloetapowo:

1. **Nazwa kampanii** — zawiera słowo "brand" (case-insensitive). Najsilniejszy sygnał.
2. **Typ kampanii** — Brand to ZAWSZE kampania Search. PMax, Shopping, DG, Display — to nie kampanie brandowe.
3. **Współczynnik konwersji** — Brand mają najwyższy Conv.Rate i ROAS na koncie. Jeśli kampania Search ma ROAS 3-10x wyższy niż inne — silny sygnał Brand.
4. **Słowa kluczowe** — pasują do nazwy domeny, nazwy sklepu lub nazwy marki.

**Algorytm:**
- Nazwa zawiera "brand" + typ = Search → **Brand** (pewność wysoka)
- Typ = Search + ROAS >3x średniej + keywords = nazwa domeny → **Brand** (pewność wysoka)
- Tylko nazwa zawiera "brand" ale typ ≠ Search → **nie klasyfikuj jako Brand**

**Kampanie Brand zawsze mają wysoki ROAS** — nie chwal ich za sam ROAS. Zamiast tego:
- Porównuj brand period-over-period (m/m, YoY) — ruch brandowy rośnie czy spada?
- Spadek ruchu brandowego = poważny sygnał ostrzegawczy
- Metryki do śledzenia: kliknięcia, impressions, IS (impression share), koszt. Nie ROAS.
- Benchmark: brand IS powinien być >90%. Poniżej = konkurencja licytuje na Twój brand

## Strategia ustalania stawek — co sprawdzać przy diagnostyce

Przy każdej analizie kampanii **ZAWSZE sprawdź**:
1. **Jaka strategia** (`campaign.bidding_strategy_type`)
2. **Czy ma ustawiony cel** (target_roas / target_cpa) — i czy to celowe
3. **Faktyczny ROAS/CPA** z ostatnich 30 dni vs cel (jeśli ustawiony)
4. **Potencjał kampanii** — IS, LostRank, trend wydatków, wolumen konwersji

### Maximize Conversion Value / Maximize Conversions BEZ celu

Brak target ROAS/CPA **nie jest automatycznie problemem**. Może być świadoma decyzja:
- Zbieranie danych — nowa kampania potrzebuje konwersji do nauki
- Maksymalizacja widoczności — świadome ryzyko większych wydatków
- Testowanie — ile algorytm wygeneruje bez ograniczeń

### Kiedy REKOMENDOWAĆ ustawienie celu

Nie mów "ustaw cel" — przeprowadź diagnostykę:
1. Aktualny ROAS/CPA — jaki zwrot?
2. Potencjał — IS, LostRank
3. Trend — ROAS rośnie czy spada?
4. Ryzyko — ROAS < 200% przy braku celu = brak mechanizmu obronnego
5. Kontekst produktu — zapytaj o specyfikę

### Query: sprawdzenie strategii
```sql
SELECT
  campaign.id, campaign.name, campaign.status,
  campaign.bidding_strategy_type,
  campaign.maximize_conversion_value.target_roas,
  campaign.maximize_conversions.target_cpa_micros,
  campaign.target_roas.target_roas,
  campaign.target_cpa.target_cpa_micros
FROM campaign
WHERE campaign.status = 'ENABLED'
```

## Konta w systemie

Uruchom skrypt żeby pobrać listę kont:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias}, reguły: {'ustalone' if a.configured else 'brak'})")
if not accs:
    print("Brak kont w systemie")
```

Zapytaj użytkownika które konto zdiagnozować (pokaż **nazwy** kont, NIE aliasy).

## Procedura diagnostyki

1. **Załaduj konto**
   ```python
   import sys; sys.stdout.reconfigure(encoding='utf-8')
   from bdos import connect
   ctx = connect("alias-konta")
   account = ctx.account
   ```

2. **Sprawdź czy konto ma reguły**
   Jeśli `account.configured == False` lub `len(account.rules) == 0` → zaproponuj ustalenie reguł i kontekstu biznesowego (skill `/bdos-setup`). Jeśli użytkownik odmówi — kontynuuj bez reguł.

3. **Uruchom diagnostykę**
   ```python
   from bdos.engine.rule_engine import RuleEngine
   rule_engine = RuleEngine(engine=ctx.engine)
   report = rule_engine.run(ctx.account, days=30)
   ```

4. **Pokaż wyniki**
   - **Nad każdą tabelką** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*
   - Posortowane: HIGH → MEDIUM → LOW
   - Każdy finding z severity, opisem i danymi
   - Rekomendacje co zrobić

## Ad-hoc zapytania (poza diagnostyką)

Gdy potrzebujesz dodatkowych danych:

```python
result = ctx.engine.execute(
    entity="search_terms",
    metrics=["cost", "clicks", "conversions", "conv_value"],
    filters=["cost > 0", "status = ENABLED"],
    days=30, sort="cost desc", limit=50,
)
for row in result.data:  # ← .data, NIE sam result!
    print(row["term"], row["cost"], row["clicks"])
```

### SCHEMA — encje QueryEngine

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

## Obiekty zwracane — API

### QueryResult (z engine.execute())
- `.data` → list[dict] — **TO iterujesz**, NIE sam QueryResult!
- `.gaql` → str
- `.row_count` → int
- `.from_cache` → bool
- `.execution_ms` → int
- `.account_id` → str
- `.date_range` → tuple[str, str]

### DiagnosticReport (z RuleEngine.run())
- `.findings` → list[Finding]
- `.high` / `.medium` / `.low` → filtrowane po severity (properties)
- `.period` → str — **NIE** `.days`!
- `.summary` → dict: `total_issues`, `high_count`, `medium_count`, `low_count`

### Finding
- `.rule_name`, `.severity` ("high"/"medium"/"low"), `.entity_type`, `.entity_name`
- `.message` → tekst alertu
- `.raw_data` → dict z danymi — **NIE** `.data`!

## Pułapki — PRZECZYTAJ ZANIM NAPISZESZ SKRYPT

### API i obiekty
- `engine.execute()` zwraca `QueryResult` — iteruj po `.data`, NIE po samym obiekcie
- `client.query()` zwraca **krótkie klucze** (`cost`, `name`) NIE gaql (`metrics.cost_micros`). Micros i enumy konwertowane automatycznie
- **WYJĄTEK**: `average_cpc` nadal w micros — dziel przez 1_000_000
- `Finding.raw_data` NIE `Finding.data`
- `DiagnosticReport.period` NIE `DiagnosticReport.days`
- `ctx.reg` NIE `ctx.registry`

### GAQL
- **Brak OR** — trzeba osobne zapytania
- **Brak !=** — użyj NOT IN lub filtrowanie po stronie klienta
- **Pole w WHERE musi być też w SELECT** — inaczej GaqlValidator rzuci błąd
- **ZAWSZE** konwersje by conversion time (wymaga `segments.date`)

### Dane i metryki
- **ZAWSZE filtruj po status = ENABLED**
- **Pobieraj TYLKO dane z wydatkami > 0**
- **Sortuj od największych wydatków**
- **ROAS** — format procentowy (551% nie 5.51x). Pisz "Conv.Rate" nie "CR"
- **NIE pokazuj aliasów** — pokazuj nazwę konta
