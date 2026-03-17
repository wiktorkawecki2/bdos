# Wiedza ekspercka — Pisanie skryptów i zapytań

## 1. Wzorzec connect() — OBOWIĄZKOWY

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
- `ctx.store` — Store (SQLite: cache zapytań)
- `ctx.account` — obiekt konta (name, id, currency, rules, safety)
- `ctx.customer_id` — ID konta (string)
- `ctx.reg` — Registry (NIE `ctx.registry`!)

**NIGDY** nie pisz ręcznie importów `Registry`, `AdsClient`, `Store`. `connect()` eliminuje błędy z nazwami klas, kolejnością argumentów i encodingiem.

## 2. QueryEngine — używaj zamiast surowego GAQL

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
- **Agreguje wiersze dzienne** — `_by_conversion_date` wymaga `segments.date`, co rozbija dane na wiersze per dzień. Engine automatycznie je sumuje i zwraca 1 wiersz per encję (chyba że `segment_by="date"`)
- Cachuje wyniki

**Agregacja:** Gdy `segment_by` NIE jest `"date"`, engine zwraca zagregowane wyniki. Metryki addytywne (clicks, cost, conv) są sumowane. CTR i avg_cpc przeliczane z sum. Search IS — impression-weighted average. Użyj `segment_by="date"` żeby dostać surowe wiersze dzienne.

### SCHEMA — encje QueryEngine

Używaj `engine.execute(entity=..., metrics=[...], filters=[...], days=N)` zamiast surowego GAQL.

| Encja | Pola | Metryki |
|-------|------|---------|
| campaigns | name, status, type, bid_strategy, budget, target_cpa, target_roas, portfolio_strategy | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa, search_impr_share, search_lost_is_budget, search_lost_is_rank |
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
⚠️ **CTR, conv_rate** — wartości JUŻ są procentami (4.21 = 4.21%). Formatuj `:.2f%`, NIE `:.2%` (które mnoży ×100 → 421%).

## 3. Surowy GAQL — TYLKO gdy engine nie obsługuje zasobu

**NIGDY nie pisz surowego GAQL dla encji dostępnych w SCHEMA** (campaigns, adgroups, keywords, search_terms, ads, geo_settings, location_targeting itd.). Surowy GAQL omija: auto-dodawanie pól z filtrów do SELECT, field mapping (krótkie klucze), cache TTL, derived metrics. Każde ręczne zapytanie = ryzyko WHERE_NOT_IN_SELECT, KeyError, brak cache.

Jeśli engine nie obsługuje danego zasobu (np. bidding_strategy, ad_group_ad_label), użyj `client.query()`:

```python
gaql = """SELECT campaign.name, metrics.clicks, metrics.cost_micros
FROM campaign
WHERE campaign.status = 'ENABLED'
  AND segments.date BETWEEN '2026-02-01' AND '2026-02-20'"""
rows = ctx.client.query(gaql)
```

**Zwraca krótkie klucze**: `cost` (nie `metrics.cost_micros`), `name` (nie `campaign.name`). Micros i enumy konwertowane automatycznie.

**Mapowanie kluczy po konwersji** — najczęstsze pułapki:

| Zapytanie GAQL | Klucz w wyniku | Uwagi |
|----------------|---------------|-------|
| `metrics.cost_micros` | `cost` | /1M + strip `_micros` |
| `campaign_budget.amount_micros` | `budget` | /1M + strip `_micros` + rename `amount`→`budget` |
| `campaign.name` | `name` | strip prefix campaign |
| `campaign.maximize_conversion_value.target_roas` | `target_roas` | PMax/Search |
| `campaign.target_roas.target_roas` | `target_roas` | Standard Shopping/Display (engine scala automatycznie) |
| `campaign_budget.explicitly_shared` | `explicitly_shared` | strip prefix |

**NIE używaj**: `r.get('budget_amount_micros')`, `r.get('amount_micros')`, `r.get('budget_amount')` — te klucze NIE ISTNIEJĄ. Prawidłowo: **`r.get('budget')`** (już w walucie, nie w micros).

**WYJĄTEK**: `average_cpc` nadal w micros — dziel przez 1_000_000.

## 4. GAQL — pułapki

| Problem | Rozwiązanie |
|---------|------------|
| `OR` w WHERE | Nie obsługiwane — zrób osobne zapytania |
| `!=` w WHERE | Nie obsługiwane — użyj `NOT IN` lub osobnych filtrów |
| Pole w WHERE ale nie w SELECT | **MUSI** być w obu — GaqlValidator rzuci błąd |
| Konwersje | `metrics.conversions_by_conversion_date` (wymaga `segments.date`) — **ale NIE działa** z: `search_term_view`, `campaign_search_term_view`, `geographic_view`, `user_location_view`, oraz z segmentem `segments.ad_using_product_data`. Dla tych zasobów/segmentów: `metrics.conversions` |
| Wartość konwersji | `metrics.conversions_value_by_conversion_date` — te same ograniczenia jak wyżej |
| Enumy w filtrach | UPPERCASE w apostrofach: `campaign.status = 'ENABLED'` |

## 5. Enumy

### AdvertisingChannelType

| Wartość | Typ |
|---|---|
| 2 | SEARCH |
| 3 | DISPLAY |
| 4 | SHOPPING |
| 6 | VIDEO |
| 10 | PERFORMANCE_MAX |
| 14 | DEMAND_GEN |

### BiddingStrategyType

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

### CriterionType (najczęstsze)

| Wartość | Typ |
|---|---|
| 2 | KEYWORD |
| 7 | LOCATION |
| 9 | AD_SCHEDULE |
| 10 | AGE_RANGE |
| 11 | GENDER |
| 12 | INCOME_RANGE |
| 13 | PARENTAL_STATUS |
| 17 | PROXIMITY |
| 20 | LANGUAGE |
| 24 | USER_INTEREST |
| 31 | LOCATION_GROUP |
| 32 | CUSTOM_AUDIENCE |
| 35 | AUDIENCE |

### PositiveGeoTargetType

| Wartość | Nazwa | Znaczenie |
|---|---|---|
| 5 | PRESENCE_OR_INTEREST | Ludzie w lokalizacji LUB zainteresowani nią — **źle dla lokalnych** |
| 6 | SEARCH_INTEREST | Tylko ludzie szukający o lokalizacji — **najgorsze dla lokalnych** |
| 7 | PRESENCE | Tylko ludzie fizycznie w lokalizacji — **dobrze dla lokalnych** |

### NegativeGeoTargetType

| Wartość | Nazwa |
|---|---|
| 4 | PRESENCE_OR_INTEREST |
| 5 | PRESENCE |

### ConversionAttributionEventType

| Wartość | Nazwa | Znaczenie |
|---|---|---|
| 0 | UNSPECIFIED | — |
| 1 | UNKNOWN | Standardowe konwersje po kliknięciu (API zwraca "unknown" zamiast "interaction") |
| 2 | IMPRESSION | View-through: zobaczył reklamę, nie kliknął, skonwertował |
| 3 | INTERACTION | Kliknięcie (w praktyce API zwraca 1/unknown) |
| 4 | ENGAGED_VIEW | Obejrzał 10s+ wideo, nie kliknął, skonwertował |

### client_type (change history)

| Wartość | Źródło |
|---------|--------|
| google_ads_web_client | Google Ads UI (ręcznie) |
| google_ads_api | API (BDOS lub inne narzędzia) |
| google_ads_editor | Google Ads Editor |
| google_ads_scripts | Google Ads Scripts |
| google_ads_recommendations | Automatyczne rekomendacje Google |
| google_ads_automated_rule | Reguły automatyczne |
| google_ads_bulk_upload | Bulk upload |
| google_ads_mobile_app | Aplikacja mobilna |

### EU Political Advertising

Enum `contains_eu_political_advertising` — patrz sekcja 7 (Mutacje → Tworzenie kampanii).

## 6. Zasoby i zapytania specjalne

### Geo targeting — lokalizacje per typ kampanii

| Typ kampanii | Lokalizacje w | Zasób API |
|---|---|---|
| Search | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| Display | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| Video | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| PMax | campaign level | `campaign_criterion` type=LOCATION |
| **Demand Gen** | **ad group level** | **`ad_group_criterion` type=LOCATION** |

Demand Gen NIE trzyma lokalizacji w `campaign_criterion` — zawsze sprawdzaj `ad_group_criterion`.
Jeśli Demand Gen używa promienia (radius/proximity) — to jest na poziomie kampanii.

### PMax — mapowanie kanałów

PMax nie ma osobnych kampanii per kanał — trzeba rozdzielić po `segments.ad_network_type` + `segments.ad_using_product_data`.

#### Query: kanały kampanii PMax

```sql
SELECT
  campaign.id,
  campaign.name,
  campaign.advertising_channel_type,
  campaign.status,
  segments.ad_network_type,
  segments.ad_using_product_data,
  metrics.cost_micros,
  metrics.clicks,
  metrics.conversions,
  metrics.conversions_value
FROM campaign
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND campaign.status = 'ENABLED'
  AND metrics.cost_micros > 0
  AND segments.date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'
```
**UWAGA**: `_by_conversion_date` jest NIEKOMPATYBILNY z `segments.ad_using_product_data` — używaj `metrics.conversions`.

#### Logika mapowania kanałów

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

**UWAGA:** `segments.ad_using_product_data` jest **NIEKOMPATYBILNY** z `metrics.conversions_by_conversion_date` i `metrics.conversions_value_by_conversion_date`. Używaj standardowych `metrics.conversions` i `metrics.conversions_value`.

### PMax — landing pages

```sql
SELECT
  campaign.id,
  campaign.name,
  campaign.advertising_channel_type,
  segments.ad_network_type,
  landing_page_view.unexpanded_final_url,
  metrics.cost_micros,
  metrics.clicks,
  metrics.conversions_by_conversion_date,
  metrics.conversions_value_by_conversion_date
FROM landing_page_view
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND metrics.clicks > 0
  AND segments.date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'
```

### PMax — Engaged-View Conversions

Segment `segments.conversion_attribution_event_type` pokazuje jak konwersja została przypisana (enumy → sekcja 5).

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

### PMax — search terms (campaign_search_term_view)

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
**Uwaga**: `campaign_search_term_view` NIE wspiera `_by_conversion_date`.

### shopping_performance_view

Kategorie produktowe (Shopping + PMax z feedem):

```sql
SELECT
  campaign.name,
  segments.product_type_l1,
  segments.product_type_l2,
  metrics.impressions, metrics.clicks,
  metrics.cost_micros, metrics.conversions_by_conversion_date,
  metrics.conversions_value_by_conversion_date
FROM shopping_performance_view
WHERE segments.date DURING LAST_30_DAYS
  AND metrics.cost_micros > 0
ORDER BY metrics.conversions_value DESC
```

Dzienne metryki per produkt (do analizy cenowej):

```sql
SELECT segments.date, segments.product_item_id, segments.product_title,
  metrics.clicks, metrics.impressions, metrics.cost_micros,
  metrics.conversions_by_conversion_date, metrics.conversions_value_by_conversion_date
FROM shopping_performance_view
WHERE segments.date BETWEEN '{start}' AND '{end}'
  AND metrics.impressions > 0
```

### Bid strategy — inspekcja (GAQL)

Kampania może mieć strategię **zwykłą** (campaign-level) lub **portfolio** (współdzieloną). Mają różne źródła danych o celu (target ROAS/CPA):

- **Zwykła** — cel w polach kampanii (`campaign.maximize_conversion_value.target_roas` itd.)
- **Portfolio** — pola kampanii zwracają 0! Cel jest w zasobie `bidding_strategy`

**Jak rozpoznać?** Pole `campaign.bidding_strategy` (portfolio_strategy w SCHEMA) — jeśli niepuste, kampania używa portfolio.

#### Krok 1: Kampanie z ich strategiami

```sql
SELECT
  campaign.id, campaign.name, campaign.status,
  campaign.bidding_strategy_type,
  campaign.bidding_strategy,
  campaign.maximize_conversion_value.target_roas,
  campaign.maximize_conversions.target_cpa_micros,
  campaign.target_roas.target_roas,
  campaign.target_cpa.target_cpa_micros
FROM campaign
WHERE campaign.status = 'ENABLED'
```

#### Krok 2: Portfolio strategies (dla kampanii z niepustym `campaign.bidding_strategy`)

```sql
SELECT
  bidding_strategy.resource_name,
  bidding_strategy.name,
  bidding_strategy.type,
  bidding_strategy.maximize_conversion_value.target_roas,
  bidding_strategy.maximize_conversions.target_cpa_micros
FROM bidding_strategy
```

Klucze zwrotne: `bidding_strategy_name`, `bidding_strategy_type`, `target_roas`, `target_cpa_micros`. Dopasuj po `resource_name` = `campaign.bidding_strategy`.

**Pułapka:** Bez sprawdzenia portfolio → błędna diagnoza „kampania bez celu" gdy cel jest ustawiony na strategii portfolio.

## 7. Mutacje

> **WAŻNE:** Poniższe patterny to **referencja API** — pokazują jak działa surowe Google Ads API.
> W praktyce BDOS — **ZAWSZE używaj `from bdos.core.mutations import ...`**.
> NIE kopiuj surowych przykładów do kodu. Mutations.py obsługuje proto, enumy, safety, etykiety wewnętrznie.

### Enumy w mutacjach — KRYTYCZNE

Google Ads API: **0 = UNSPECIFIED, 1 = UNKNOWN — obu NIE MOŻNA użyć w create/update.** Prawdziwe wartości zaczynają się od 2+.

| Obiekt | Pole | Wartość | Enum |
|--------|------|---------|------|
| Obiekt | Pole | Wartość | Enum |
|--------|------|---------|------|
| Campaign | `advertising_channel_type` | 2=SEARCH, 3=DISPLAY, 4=SHOPPING, 6=VIDEO, **10=PERFORMANCE_MAX**, 14=DEMAND_GEN | **NIE 9!** 9=SMART |
| Campaign | `status` | 2=ENABLED, 3=PAUSED | **4=REMOVED niedostępne przez update!** Użyj `CampaignOperation.remove` |
| SharedSet | `type_` | 2 = NEGATIVE_KEYWORDS | 3 = NEGATIVE_PLACEMENTS |
| ListingGroupFilter | `type_` | 2 = SUBDIVISION | 3 = UNIT_INCLUDED, 4 = UNIT_EXCLUDED |
| ListingGroupFilter | `listing_source` | 2 = SHOPPING | |
| Keyword | `match_type` | 2 = EXACT | 3 = PHRASE, 4 = BROAD |
| CampaignBudget | `delivery_method` | 2 = STANDARD | 3 = ACCELERATED |

**Błąd `INVALID_ENUM_VALUE: Enum value 'UNKNOWN' cannot be used`** = użyłeś wartości 1.

### Tworzenie kampanii — wymagane pola

**ZAWSZE** przy tworzeniu kampanii ustawiaj:
```python
campaign.contains_eu_political_advertising = 3  # DOES_NOT_CONTAIN — WYMAGANE, ENUM nie boolean!
campaign.advertising_channel_type = 10  # PERFORMANCE_MAX (NIE 9 — to SMART!)
```

**advertising_channel_type** — KRYTYCZNE wartości:
| Typ | Wartość |
|-----|---------|
| SEARCH | 2 |
| DISPLAY | 3 |
| SHOPPING | 4 |
| VIDEO | 6 |
| **SMART** | **9** (NIE PMax!) |
| **PERFORMANCE_MAX** | **10** |
| DEMAND_GEN | 14 |

Bez `contains_eu_political_advertising` → błąd `The required field was not present`. Dotyczy KAŻDEGO typu kampanii.

**Nie ustawiaj geo_target_type_setting** przy tworzeniu PMax — domyślne wartości są poprawne (positive: PRESENCE_OR_INTEREST, negative: PRESENCE). Ręczne ustawianie wymaga znajomości dokładnych enumów, które różnią się między positive i negative.

### Usuwanie kampanii — CampaignOperation.remove

**NIE MOŻNA** ustawić `campaign.status = REMOVED` przez update. Użyj `remove`:

```python
op = CampaignOperation()
op.remove = f"customers/{customer_id}/campaigns/{campaign_id}"
campaign_service.mutate_campaigns(customer_id=cid, operations=[op])
```

### Limity kampanii PMax

- **Max 100 kampanii PMax per konto** (enabled + paused, nie removed)
- Błąd: `ENABLED_UBERVERSAL_CAMPAIGNS_PER_CUSTOMER` z `existing_count: 100`
- Gdy limit blokuje tworzenie nowej kampanii:
  1. Poinformuj użytkownika o limicie
  2. Znajdź kandydatów: paused PMax bez wydatków od najdłuższego czasu
  3. Pokaż listę z datami ostatnich wydatków
  4. **Czekaj na zgodę użytkownika** przed usunięciem — usunięcie kampanii jest nieodwracalne

### Shared negative keyword list — gotowy pattern

**Typ dopasowania wykluczeń — ZAWSZE pytaj użytkownika.** Phrase match dla ogólnych fraz, exact match dla długiego ogona i specyficznych przypadków. Nie zakładaj domyślnego typu.

```python
from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.shared_set_service import SharedSetOperation
from google.ads.googleads.v23.services.types.shared_criterion_service import SharedCriterionOperation
from google.ads.googleads.v23.services.types.campaign_shared_set_service import CampaignSharedSetOperation
from google.ads.googleads.v23.resources.types.shared_set import SharedSet
from google.ads.googleads.v23.resources.types.shared_criterion import SharedCriterion
from google.ads.googleads.v23.resources.types.campaign_shared_set import CampaignSharedSet

# 1) Utwórz listę
shared_set = SharedSet()
shared_set.name = "BDOS:Wykluczenia"
shared_set.type_ = 2  # NEGATIVE_KEYWORDS (NIE 1!)
op = MutateOperation(shared_set_operation=SharedSetOperation(create=shared_set))
resp = service.mutate(customer_id=customer_id, mutate_operations=[op])
shared_set_rn = resp.mutate_operation_responses[0].shared_set_result.resource_name

# 2) Dodaj słowa kluczowe — PHRASE MATCH
ops = []
for kw in ["fraza1", "fraza2"]:
    sc = SharedCriterion()
    sc.shared_set = shared_set_rn
    sc.keyword.text = kw
    sc.keyword.match_type = 3  # PHRASE (2=EXACT, 3=PHRASE, 4=BROAD)
    ops.append(MutateOperation(shared_criterion_operation=SharedCriterionOperation(create=sc)))
service.mutate(customer_id=customer_id, mutate_operations=ops)

# 3) Podepnij do kampanii
css = CampaignSharedSet()
css.campaign = f"customers/{customer_id}/campaigns/{campaign_id}"
css.shared_set = shared_set_rn
op = MutateOperation(campaign_shared_set_operation=CampaignSharedSetOperation(create=css))
service.mutate(customer_id=customer_id, mutate_operations=[op])
```

#### Resource names — shared criteria

- **Create/query**: `customers/{cid}/sharedSets/{set_id}`
- **Remove criterion**: `customers/{cid}/sharedCriteria/{set_id}~{criterion_id}` (tylda, NIE slash!)

### Mutacje — prawidłowy pattern (use_proto_plus=False)

Projekt używa `use_proto_plus=False` — obiekty to **czyste protobuf**, NIE proto-plus wrappery.

**Prawidłowo** — ustaw pola bezpośrednio na `op.update`:
```python
op = AdOperation()
op.update.resource_name = f"customers/{customer_id}/ads/{ad_id}"
op.update.final_urls.append("https://example.com")
op.update_mask.CopyFrom(field_mask_pb2.FieldMask(paths=["final_urls"]))
```

**BŁĘDNE wzorce** (crash):
- `ad._pb.CopyFrom(...)` — `_pb` nie istnieje z `use_proto_plus=False`
- `op.update.CopyFrom(ad)` — `CopyFrom` nie działa na proto-plus wrappery
- Tworzenie osobnego obiektu `Ad()` i kopiowanie do `op.update` — niepotrzebne

### Edycja reklam RSA (zmiana URL, nagłówków, opisów)

```python
from google.ads.googleads.v23.services.types.ad_service import AdOperation
from google.protobuf import field_mask_pb2

ad_service = ctx.client._client.get_service("AdService")

op = AdOperation()
op.update.resource_name = f"customers/{customer_id}/ads/{ad_id}"
op.update.final_urls.append("https://nowy-url.pl/kategoria")
op.update_mask.CopyFrom(field_mask_pb2.FieldMask(paths=["final_urls"]))

resp = ad_service.mutate_ads(customer_id=customer_id, operations=[op])
```

**NIE usuwaj i nie twórz RSA od nowa** — to kasuje historię i Quality Score. Edytuj przez `AdOperation`.

### Zmiana bidding strategy — pułapki

**Pole `maximize_clicks` NIE ISTNIEJE** na obiekcie Campaign w proto. Maximize Clicks = `target_spend`.

**`change_bidding()` obsługuje 7 strategii**: `max_value`, `target_roas`, `max_conversions`, `target_cpa`, `maximize_clicks`, `manual_cpc`, `target_impression_share`.

Mapowanie nazw strategii na pola Campaign proto:

| Strategia | Pole proto | Subfields | Uwagi |
|-----------|-----------|-----------|-------|
| Manual CPC | `manual_cpc` | `enhanced_cpc_enabled` (= False) | |
| ~~Enhanced CPC~~ | ~~`manual_cpc`~~ | ~~`enhanced_cpc_enabled` (= True)~~ | **DEPRECATED** — Google wycofał ECPC dla Search (2024). Zwraca `OPERATION_NOT_PERMITTED_FOR_CONTEXT` |
| Maximize Clicks | `target_spend` | `target_spend_micros`, `cpc_bid_ceiling_micros` | 0 = bez limitu |
| Maximize Conversions | `maximize_conversions` | `target_cpa_micros` | 0 = bez celu |
| Target CPA | `maximize_conversions` | `target_cpa_micros` (> 0) | To samo pole co Max Conv — target > 0 = Target CPA |
| Maximize Conv. Value | `maximize_conversion_value` | `target_roas` | 0 = bez celu |
| Target ROAS | `maximize_conversion_value` | `target_roas` (> 0) | To samo pole co Max Conv Value — target > 0 = Target ROAS |
| Target Impression Share | `target_impression_share` | `location`, `location_fraction_micros`, `cpc_bid_ceiling_micros` | location: 2=ANYWHERE, 3=TOP, 4=ABSOLUTE_TOP |
| Manual CPM | `manual_cpm` | — | Tylko Display/Video, NIE Search |

**Gdzie żyje cel biddingowy — per typ kampanii:**

Target ROAS i Target CPA żyją w **różnych polach API** zależnie od typu kampanii:

| Typ kampanii | Cel ROAS — pole API | Cel CPA — pole API |
|---|---|---|
| **PMax** | `campaign.maximize_conversion_value.target_roas` | `campaign.maximize_conversions.target_cpa_micros` |
| **Search** | `campaign.maximize_conversion_value.target_roas` | `campaign.maximize_conversions.target_cpa_micros` |
| **Standard Shopping** | `campaign.target_roas.target_roas` (standalone!) | nie obsługuje CPA |
| **Display** | `campaign.maximize_conversion_value.target_roas` | `campaign.target_cpa.target_cpa_micros` (standalone!) |

**Display to hybryda**: ROAS jak PMax (maximize_*), ale CPA jak Shopping (standalone).

**Engine obsługuje to automatycznie** — `BIDDING_ALT_FIELDS` w `query_engine.py` dodaje oba warianty pól do SELECT, a `_convert_row` w `client.py` zachowuje niezerową wartość z dowolnego źródła. Użytkownik zawsze widzi jedno pole `target_roas` / `target_cpa` niezależnie od typu kampanii.

**Dostępność strategii per typ kampanii:**

| Strategia | Search | Shopping | PMax | Display |
|-----------|--------|----------|------|---------|
| Manual CPC | OK | OK | **N/A** | OK |
| Maximize Clicks | OK | OK | **N/A** | OK |
| Maximize Conversions | OK | **N/A** | OK | OK |
| Target CPA | OK | **N/A** | OK | OK |
| Max Conv. Value | OK | OK | OK | OK |
| Target ROAS | OK | OK | OK | OK |
| Target Impression Share | OK | **N/A** | **N/A** | **N/A** |

**Zablokowane kombinacje** (API zwraca `OPERATION_NOT_PERMITTED`):
- **PMax**: Manual CPC, Maximize Clicks, TIS — obsługuje TYLKO Smart Bidding (4 strategie value/conv-based)
- **Shopping**: Target CPA, Maximize Conversions, TIS — optymalizuje na wartość, nie liczbę konwersji
- **Display**: TIS

**KRYTYCZNE — update_mask musi zawierać SUBFIELDS, nie top-level pole:**

```python
# ŹLE — błąd FIELD_HAS_SUBFIELDS:
op.update_mask.paths.append('target_spend')

# DOBRZE:
op.update.target_spend.target_spend_micros = 0  # 0 = bez limitu
op.update_mask.paths.append('target_spend.target_spend_micros')
```

**Samo "dotknięcie" pola nie wystarczy** — trzeba ustawić wartość subfield. Puste proto (access bez assignment) = API zwróci success ale nic nie zmieni.

```python
# Przykład: Manual CPC → Maximize Clicks
op = client.get_type('CampaignOperation')
op.update.resource_name = campaign_rn
op.update.target_spend.target_spend_micros = 0
op.update_mask.paths.append('target_spend.target_spend_micros')
op.update_mask.paths.append('target_spend.cpc_bid_ceiling_micros')
campaign_service.mutate_campaigns(customer_id=cid, operations=[op])
```

### Budżety — explicitly_shared = False

API domyślnie tworzy budżet **współdzielony** (`explicitly_shared = True`). ZAWSZE ustaw:

```python
budget.explicitly_shared = False
```

Po utworzeniu nie da się zmienić `explicitly_shared` — trzeba nowy budżet.

### Etykiety (labels) — automatyczne

Etykiety `BDOS:DD.MM` są dodawane **automatycznie** przez `client.mutate()` i `_apply_label()` w `mutations.py`. NIE trzeba ich ręcznie tworzyć ani podpinać — system robi to sam po każdej mutacji (chyba że `skip_labels: true`).

### GAQL — pola które NIE ISTNIEJĄ

Nie próbuj odpytywać tych pól (crash `UNRECOGNIZED_FIELD`):
- `campaign.url_suffix` — nie istnieje w GAQL
- `campaign.tracking_url_template` — nie istnieje w GAQL

### Listing group filters — PMax feed-only

Struktura drzewiasta:
- **Root** = `SUBDIVISION` (node grupujący, `parent_listing_group_filter` pusty)
- **Dzieci** = `UNIT_INCLUDED` (z `case_value`, np. `product_item_id.value = "1234"`)
- **"Everything else"** = `UNIT_EXCLUDED` (ten sam wymiar ale BEZ wartości)

#### Gotowy pattern

```python
from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.asset_group_listing_group_filter_service import AssetGroupListingGroupFilterOperation
from google.ads.googleads.v23.resources.types.asset_group_listing_group_filter import (
    AssetGroupListingGroupFilter, ListingGroupFilterDimension
)

customer_id = "CUSTOMER_ID"
asset_group_id = "ASSET_GROUP_ID"
asset_group_rn = f"customers/{customer_id}/assetGroups/{asset_group_id}"
gads_client = ctx.client._client
google_ads_service = gads_client.get_service("GoogleAdsService")

# Temp resource names (ujemne ID po tyldzie)
root_rn = f"customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~-1"

# 1) Root SUBDIVISION
root_filter = AssetGroupListingGroupFilter()
root_filter.resource_name = root_rn
root_filter.asset_group = asset_group_rn
root_filter.type_ = 2   # SUBDIVISION
root_filter.listing_source = 2   # SHOPPING
root_op = AssetGroupListingGroupFilterOperation(create=root_filter)
ops = [MutateOperation(asset_group_listing_group_filter_operation=root_op)]

# 2) UNIT_INCLUDED per produkt
product_ids = ["1234", "5678"]
for i, pid in enumerate(product_ids):
    p_rn = f"customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~{-(i+2)}"
    dim = ListingGroupFilterDimension()
    dim.product_item_id = ListingGroupFilterDimension.ProductItemId(value=pid)
    p_filter = AssetGroupListingGroupFilter()
    p_filter.resource_name = p_rn
    p_filter.asset_group = asset_group_rn
    p_filter.type_ = 3  # UNIT_INCLUDED
    p_filter.listing_source = 2
    p_filter.parent_listing_group_filter = root_rn
    p_filter.case_value = dim
    ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=p_filter)))

# 3) Everything else — UNIT_EXCLUDED (wymiar bez wartości!)
ee_rn = f"customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~{-(len(product_ids)+2)}"
ee_dim = ListingGroupFilterDimension()
ee_dim.product_item_id = ListingGroupFilterDimension.ProductItemId()  # BEZ value!
ee_filter = AssetGroupListingGroupFilter()
ee_filter.resource_name = ee_rn
ee_filter.asset_group = asset_group_rn
ee_filter.type_ = 4  # UNIT_EXCLUDED
ee_filter.listing_source = 2
ee_filter.parent_listing_group_filter = root_rn
ee_filter.case_value = ee_dim
ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=ee_filter)))

# WYŚLIJ — WSZYSTKIE operacje w jednym atomowym mutate
response = google_ads_service.mutate(customer_id=customer_id, mutate_operations=ops)
```

#### Pułapki listing group filters
- **MUSZĄ być w jednej atomowej operacji** — NIE osobne wywołania
- **Root SUBDIVISION MUSI mieć "everything else" child**
- **"Everything else"** = ten sam wymiar ale BEZ wartości
- **Temp resource names**: format `{asset_group_id}~{ujemne_id}`
- **Importy** — `ListingGroupFilterDimension` jest w `asset_group_listing_group_filter`, NIE w `common.types`
- **ProductType.level enum**: 0=UNSPECIFIED, 1=UNKNOWN, **2=LEVEL1**, 3=LEVEL2, 4=LEVEL3, 5=LEVEL4, 6=LEVEL5

#### Limity drzew PMax (przetestowane)

| Parametr | Testowane | Wynik |
|----------|-----------|-------|
| **Szerokość** (flat, 1 poziom) | 10, 20, 50 węzłów | OK — 50 item IDs bez problemu |
| **Głębokość** (product_type L1→L5) | 2, 3, 4, 5 poziomów | OK — 5 poziomów (max ProductType) działa |
| **Mieszane wymiary** | brand→L1→L2, CL0→brand→L1 | OK — różne wymiary na różnych poziomach |
| **Szerokość + głębokość** | 5 brands × 3 types | OK — 26 węzłów, 2 poziomy |
| **INCLUDED + EXCLUDED mix** | selektywne per brand | OK — mix na jednym poziomie |
| **Remove + create atomowo** | topological sort | OK — usuwanie starego i tworzenie nowego w jednym mutate |

**Wnioski:**
- **Nie ma praktycznego limitu szerokości** — 50+ węzłów na poziomie OK
- **Max 5 poziomów** ProductType (L1-L5), ale mieszając wymiary (brand→type→CL) można budować głębsze drzewa
- **Topological sort przy usuwaniu** — ZAWSZE liście przed rodzicami (inaczej `LISTING_GROUP_REFERENCED_NOT_FOUND`)
- **"Others" na KAŻDYM poziomie** — wymiar BEZ wartości (np. `ProductType(level=2)` bez `value`)
- **Atomowa operacja** — remove starych + create nowych w jednym `mutate()` — bezpieczne i szybkie

#### Tworzenie asset group — kolejność
1. **Asset group** — `AssetGroupService.mutate_asset_groups()` (osobne wywołanie!)
2. **Listing group filters** — `GoogleAdsService.mutate()` z `MutateOperation` (atomowo, po utworzeniu asset group)

NIE twórz asset group i listing filters w jednym `mutate()` — asset group musi istnieć zanim dodasz filtry.

#### Wymiary w GAQL — kolizja kluczy
`case_value.product_type.value` i `case_value.product_brand.value` oba mapują na krótki klucz `value`. Gdy potrzebujesz rozróżnić wymiary — odpytuj je osobno lub sprawdzaj `level` (product_type ma level > 0, brand nie).

### Listing group filters — zapytania GAQL

**Prawidłowe pola** `asset_group_listing_group_filter` (API v23):

```
resource_name, id, type, listing_source, asset_group, parent_listing_group_filter,
case_value.product_brand.value,
case_value.product_category.category_id, case_value.product_category.level,
case_value.product_channel.channel,
case_value.product_condition.condition,
case_value.product_custom_attribute.value, case_value.product_custom_attribute.index,
case_value.product_item_id.value,
case_value.product_type.value, case_value.product_type.level,
path.dimensions
```

**NIE ISTNIEJĄ** pola: `.vertical`, `.dimension_type`, `.dimension_value` — użycie = crash.

Przykład zapytania:
```sql
SELECT
  asset_group_listing_group_filter.resource_name,
  asset_group_listing_group_filter.id,
  asset_group_listing_group_filter.type,
  asset_group_listing_group_filter.parent_listing_group_filter,
  asset_group_listing_group_filter.case_value.product_type.value,
  asset_group_listing_group_filter.case_value.product_type.level,
  asset_group.id, asset_group.name
FROM asset_group_listing_group_filter
WHERE asset_group.campaign = 'customers/{cid}/campaigns/{campaign_id}'
```

### PMax vs Shopping — różnice

| Cecha | PMax | Standard Shopping |
|-------|------|-------------------|
| Grupy | Asset Groups | Ad Groups |
| Filtrowanie | `AssetGroupListingGroupFilter` | `AdGroupCriterion` (type=LISTING_GROUP) |
| Serwis | `AssetGroupListingGroupFilterService` | `AdGroupCriterionService` |
| Typy node | UNIT_INCLUDED (3) / UNIT_EXCLUDED (4) | UNIT (3) zawsze |
| Wykluczenie | `type_ = 4` (UNIT_EXCLUDED) | `criterion.negative = True` |
| `listing_source` | wymagane (2=SHOPPING) | **NIE ISTNIEJE** |
| `cpc_bid_micros` | nie dotyczy (Smart Bidding) | **WYMAGANE** dla UNIT |
| ProductType LEVEL1 | **2** | **7** |

**KRYTYCZNE — ProductTypeLevel ma INNE wartości:**
- PMax (`ListingGroupFilterProductTypeLevel`): LEVEL1=2, LEVEL2=3, LEVEL3=4, LEVEL4=5, LEVEL5=6
- Shopping (`ProductTypeLevel`): LEVEL1=**7**, LEVEL2=**8**, LEVEL3=**9**, LEVEL4=**10**, LEVEL5=**11**

### Standard Shopping — product partition tree (gotowy pattern)

```python
from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.ad_group_criterion_service import AdGroupCriterionOperation
from google.ads.googleads.v23.resources.types.ad_group_criterion import AdGroupCriterion

customer_id = ctx.customer_id
ad_group_id = "AD_GROUP_ID"
ad_group_rn = f"customers/{customer_id}/adGroups/{ad_group_id}"
google_ads_service = ctx.client._client.get_service("GoogleAdsService")

ops = []

# 1) Root SUBDIVISION
root_rn = f"customers/{customer_id}/adGroupCriteria/{ad_group_id}~-1"
root = AdGroupCriterion()
root.resource_name = root_rn
root.ad_group = ad_group_rn
root.status = 2  # ENABLED
root.listing_group.type_ = 2  # SUBDIVISION
ops.append(MutateOperation(ad_group_criterion_operation=AdGroupCriterionOperation(create=root)))

# 2) Child UNIT per category
child = AdGroupCriterion()
child.ad_group = ad_group_rn
child.status = 2
child.cpc_bid_micros = 1_000_000  # 1.00 — WYMAGANE dla UNIT!
child.listing_group.type_ = 3  # UNIT
child.listing_group.parent_ad_group_criterion = root_rn
child.listing_group.case_value.product_type.value = "Bielizna"
child.listing_group.case_value.product_type.level = 7  # LEVEL1 = 7 (NIE 2!)
ops.append(MutateOperation(ad_group_criterion_operation=AdGroupCriterionOperation(create=child)))

# 3) "Everything else" — wymiar bez wartości
ee = AdGroupCriterion()
ee.ad_group = ad_group_rn
ee.status = 2
ee.cpc_bid_micros = 500_000
ee.listing_group.type_ = 3  # UNIT
ee.listing_group.parent_ad_group_criterion = root_rn
ee.listing_group.case_value.product_type.level = 7  # LEVEL1, brak value = "others"
ops.append(MutateOperation(ad_group_criterion_operation=AdGroupCriterionOperation(create=ee)))

# Atomowo
response = google_ads_service.mutate(customer_id=customer_id, mutate_operations=ops)
```

#### "Everything else" dla brand
`ProductBrandInfo` to proto-plus wrapper — `SetInParent()` nie działa bezpośrednio. Użyj `_pb`:
```python
ee.listing_group.case_value.product_brand._pb.SetInParent()  # "others" dla brand
```
Dla `product_type` wystarczy ustawić `level` bez `value`.

#### Dostępne wymiary (dimensions) i enumy

| Wymiar | Pole case_value | "Others" | Uwagi |
|--------|----------------|----------|-------|
| Product Type L1-L5 | `product_type.value` + `.level` | `.level` bez `.value` | Level: 7=L1, 8=L2, 9=L3, 10=L4, 11=L5 |
| Brand | `product_brand.value` | `._pb.SetInParent()` | Proto-plus wrapper — wymaga `_pb` |
| Product Item ID | `product_item_id.value` | `._pb.SetInParent()` | Konkretne SKU |
| Custom Label 0-4 | `product_custom_attribute.value` + `.index` | `.index` bez `.value` | Index: 7=CL0, 8=CL1, 9=CL2, 10=CL3, 11=CL4 |
| Condition | `product_condition.condition` | `._pb.SetInParent()` | 3=NEW, 4=REFURBISHED, 5=USED |
| Channel | `product_channel.channel` | `._pb.SetInParent()` | 2=ONLINE, 3=LOCAL |

**Enum start values (Shopping vs PMax — INNE!):**
- Shopping `ProductCustomAttributeIndex`: INDEX0=**7**, INDEX1=**8**, INDEX2=**9**, INDEX3=**10**, INDEX4=**11**
- PMax `ListingGroupFilterCustomAttributeIndex`: INDEX0=**2**, INDEX1=**3** itd.
- Ten sam wzorzec co ProductTypeLevel — Shopping enumy zaczynają od 7, PMax od 2

#### Zagnieżdżanie wymiarów (nesting)

Dowolne kombinacje wymiarów w drzewie. Przetestowane wzorce:
- Brand → Product Type L1 → L2 (3 poziomy)
- Custom Label 0 → Brand (mieszane wymiary)
- Brand → Custom Label 1 (odwrócony mix)
- Product Type L1 → L2 (ten sam wymiar, różne levels)

**Każdy SUBDIVISION musi mieć "others" child** na TYM SAMYM poziomie wymiaru.

#### Zamiana drzewa (replace)
Aby zmienić partition tree: usuń stare criteria i utwórz nowe — **wszystko w jednym atomowym `mutate()`**.

**KRYTYCZNE — kolejność usuwania (topological sort):**
Usuwaj od liści do korzenia. W zagnieżdżonym drzewie:
1. Najpierw UNIT (liście)
2. Potem child SUBDIVISION (głębsze przed płytszymi)
3. Na końcu root SUBDIVISION

Bez tego → `Listing group referenced in the operation was not found in the ad group`.

#### Pułapki Shopping partition tree
- **`cpc_bid_micros` WYMAGANE** dla UNIT — bez niego: `The required field was not present`
- **ProductTypeLevel: 7=LEVEL1** (NIE 2 jak w PMax!) — wartość 2 = `UNKNOWN_ENUM_VALUE`
- **CustomAttributeIndex: 7=INDEX0** (NIE 2 jak w PMax!) — ten sam wzorzec
- **Brand/ItemID/Condition/Channel "others"**: `._pb.SetInParent()` (proto-plus wrappery)
- **ProductType/CustomAttribute "others"**: ustawić `.level`/`.index` bez `.value` (same proto, nie trzeba `_pb`)
- **Usuwanie drzewa**: topological sort — liście przed parent. Kolejność operacji w `mutate()` MA znaczenie
- **Bez listing group = brak produktów** — Google NIE tworzy domyślnego roota dla Shopping
- **Single UNIT (all products)**: root bez SUBDIVISION, `listing_group.type_=3`, brak parent/case_value

## 8. Obiekty zwracane — API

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

### OpeningReport (z fetch_opening_report())
```
.type_summaries: list[CampaignTypeSummary]  # per typ kampanii
.top_campaigns: list[dict]                   # top kampanie po wydatkach
.medians: dict                               # med_cpa, med_roas, med_cpc, med_cost
.obvious_issues: list[str]
.total_cost: float
.total_conversions: float
.daily_avg_cost: float
```

### CampaignTypeSummary
```
.campaign_type: str
.count: int
.active: int
.paused: int
.cost: float
.conversions: float
.conv_value: float
```

## 9. Pułapki — kompletna lista

Te błędy się powtarzają. **Każdy z nich = crash lub złe wyniki**:

### API i obiekty
- **`engine.execute(filters=...)` — to `list[str]`**, NIE dict! Poprawnie: `filters=["cost > 100"]`. Źle: `filters={"cost": ">100"}` — dict iteruje po kluczach, generuje nieprawidłowy GAQL. Jeśli potrzebujesz filtrować po metryce — filtruj w Pythonie: `[r for r in result.data if r["cost"] > 0]`
- `engine.execute()` zwraca `QueryResult` — iteruj po `.data`, NIE po samym obiekcie
- `client.query()` zwraca **krótkie klucze** (`cost`, `name`, `clicks`) NIE gaql (`metrics.cost_micros`). Micros i enumy konwertowane automatycznie. **NIE ZGADUJ kluczy — ZAWSZE `print(rows[0].keys())` przed dostępem do pól!**
- **Short keys = ostatni segment ścieżki**: `ad_group_criterion.keyword.text` → `text` (NIE `keyword_text`!). `campaign_criterion.negative` → `negative`. `campaign_budget.amount_micros` → `budget` (po konwersji micros)
- **WYJĄTEK**: `average_cpc` nadal w micros — dziel przez 1_000_000
- **Short keys — pola `name`, `status`, `id`, `type`**: dla campaign → `name`, `status`, `id`, `type`. Dla WSZYSTKICH INNYCH zasobów → z prefixem: `ad_group_name`, `ad_group_status`, `label_id`, `label_name` itd. Reguła: jeśli parent ≠ campaign → prefix `{parent}_`
- **SCHEMA nie ma wszystkich filtrów** — np. `keywords` nie obsługuje filtra `campaign_id`. Gdy potrzebujesz filtrować encję po kampanii a SCHEMA tego nie wspiera → użyj raw GAQL z `campaign.id` przez `client.query()`
- `Finding.raw_data` NIE `Finding.data`
- `DiagnosticReport.period` NIE `DiagnosticReport.days`
- `BdosContext` pole to `ctx.reg` NIE `ctx.registry`. Pola: ctx.client, ctx.engine, ctx.store, ctx.reg, ctx.account
- `Registry()` properties to NIE metody — pisz `reg.xyz` NIE `reg.xyz()`
- Klasa to `AdsClient` NIE `GoogleAdsClient`

### GAQL
- **GAQL nie obsługuje OR** — trzeba osobne zapytania
- **GAQL nie obsługuje !=** — użyj NOT IN lub osobnych filtrów
- **Pole w WHERE musi być też w SELECT** — inaczej GaqlValidator rzuci błąd
- **Konwersje by conversion time**: `metrics.conversions_by_conversion_date` i `metrics.conversions_value_by_conversion_date` (wymaga `segments.date`). Obsługiwane przez: `campaign`, `ad_group`, `keyword_view`, `ad_group_ad`. **NIE obsługiwane** przez: `search_term_view`, `campaign_search_term_view`, `geographic_view`, `user_location_view` — te zasoby używają standardowych `metrics.conversions`. Engine obsługuje to automatycznie per encja SCHEMA
- **`segments.ad_using_product_data`** — NIEKOMPATYBILNY z `_by_conversion_date`. Używaj `metrics.conversions` i `metrics.conversions_value`

### Ad-hoc skrypty
- **ZAWSZE** `from bdos import connect; ctx = connect("alias")` — NIGDY ręczne importy Registry/AdsClient/Store
- **ZAWSZE** na Windows: `import sys; sys.stdout.reconfigure(encoding='utf-8')` na początku skryptu
- **ZAWSZE** uruchamiaj z `PYTHONIOENCODING=utf-8`
- Python: `!=` nie `\!=`
- **NIE wymyślaj testowych ID** — pytaj użytkownika o prawdziwe
- **Aliasy kont — NIE zgaduj separatora!** Mogą być myślniki (`firma-pl`) LUB kropki (`firma.sk`). Gdy użytkownik poda "firma sk" — sprawdź `Registry().aliases()` zanim użyjesz aliasu

### Mutacje
- **Tworzenie kampanii**: ZAWSZE `campaign.contains_eu_political_advertising = 3` — wymagane pole, bez niego = crash
- **Enumy**: 0=UNSPECIFIED, 1=UNKNOWN — obu NIE MOŻNA użyć. Prawdziwe wartości od 2+
- **use_proto_plus=False**: ustaw pola na `op.update.field = value`. NIE używaj `CopyFrom(ad)`, `._pb`, ani tworzenia osobnego obiektu do kopiowania
- **Bidding strategy**: `maximize_clicks` NIE ISTNIEJE jako pole Campaign. Użyj `target_spend`. Pełna tabela → sekcja 7 "Zmiana bidding strategy"
- **update_mask — subfields**: pola z sub-message (bidding, settings) wymagają ścieżek do subfields: `target_spend.target_spend_micros` NIE `target_spend`. Bez tego → `FIELD_HAS_SUBFIELDS` error
- **Puste proto = silent no-op**: samo "dotknięcie" proto pola (`op.update.target_spend`) bez ustawienia wartości → API zwróci success ale nic nie zmieni
- **Enumy z logicznym zerem ≠ proto 0**: `MinuteOfHour.ZERO = 2` (nie 0!), `DayOfWeek.MONDAY = 2` (nie 1!). Pisząc `ad_schedule.start_minute = 0` ustawiasz `UNSPECIFIED` → API rzuci `REQUIRED field not present`. ZAWSZE używaj named enum: `MinuteOfHour.ZERO`, `DayOfWeek.MONDAY` itd. Dotyczy KAŻDEGO enuma gdzie wartość logiczna "zero/pierwsza" ma proto int > 0

### Listing group filters (GAQL)
- **NIE ISTNIEJĄ** pola: `.vertical`, `.dimension_type`, `.dimension_value` — crash
- Prawidłowe pola wymiarów: `case_value.product_type.value`, `case_value.product_category.category_id`, `case_value.product_item_id.value`, `case_value.product_brand.value` itd.
- Pełna lista → sekcja 7 "Listing group filters — zapytania GAQL"

### Inne
- **Historia zmian** — `engine.changes_by_label(label)` pobiera zmiany z Google Ads po etykiecie
- Zasady filtrowania, sortowania i prezentacji danych → knowledge-domain.md § 1 i § 7

## 10. Quotas i rate limits

### Dzienne limity operacji

| Access level | Produkcja | Test |
|-------------|-----------|------|
| **Explorer** | 2 880 ops/dzień | 15 000 ops/dzień |
| **Basic** | 15 000 ops/dzień | 15 000 ops/dzień |

Przekroczenie → `RESOURCE_EXHAUSTED`. Nieudane requesty (zwracające `GoogleAdsFailure`) **LICZĄ SIĘ** do limitu. Błędy sieciowe — nie.

### Co liczy się jako 1 operacja

| Typ requestu | Operacje |
|--------------|----------|
| Search / SearchStream | 1 (niezależnie od rozmiaru) |
| Get | 1 |
| Mutate | 1 per request (ale max 10 000 operations w jednym mutate) |
| Stronicowanie z **valid** page_token | **0** (nie liczy się!) |
| Stronicowanie z expired/invalid token | 1 (liczy się) |

### Rate limity per serwis

| Serwis | Limit |
|--------|-------|
| **KeywordPlanIdeaService** (GenerateKeywordIdeas, HistoricalMetrics, ForecastMetrics) | **1 req/s per CID** |
| GenerateAdGroupTheme | 2 req/s |
| AudienceInsightsService | ~200 req/dzień per CID |

**Burst = escalating cooldown**: kilka requestów naraz → Google narzuca cooldown 4-10s (nie 1s). Im więcej burst, tym dłuższy ban.

**KRYTYCZNE — Keyword Planner pager**: `list(response)` na wyniku `generate_keyword_ideas()` uruchamia automatyczny pager który pobiera WSZYSTKIE strony wyników naraz (burst requestów). ZAWSZE czytaj tylko `response._response.results` (pierwsza strona).

### Inne limity

| Zasób | Limit |
|-------|-------|
| Mutate operations per request | 10 000 |
| GAQL `IN` clause | 20 000 wartości |
| gRPC response size | 64 MB |
| Conversion upload per request | 2 000 |
| Billing/Budget changes | 1 per request, min 12h między zmianami |

### Jak unikać problemów

1. **Łącz operacje** — 1 mutate z 50 operacjami lepszy niż 50 osobnych mutate
2. **Keyword Planner — łącz frazy** w jeden request zamiast osobnych per fraza
3. **Nie retry'uj agresywnie** — nieudane requesty liczą się do limitu
4. **Stronicowanie** — trzymaj page_token aktualny (nie cache'uj zbyt długo)
5. **Streaming** (`SearchStream`) zamiast `Search` dla dużych wyników — 1 operacja, bez stronicowania

## 11. Eksperymenty Google Ads — weryfikacja przez API

Kampanie eksperymentalne mogą wyglądać jak normalne kampanie (status ENABLED), ale nie wydają budżetu. **ZAWSZE weryfikuj przez API**, nie po nazwie.

### Jak rozpoznać kampanię eksperymentalną

```python
# Pole campaign.experiment_type:
# 2 = BASE         — normalna kampania
# 3 = DRAFT        — szkic (draft)
# 4 = EXPERIMENT   — wariant eksperymentu

result = ctx.client.query("""
SELECT campaign.name, campaign.experiment_type
FROM campaign
WHERE campaign.status = 'ENABLED'
  AND campaign.experiment_type = 4
""")
# Wynik = kampanie które są wariantami eksperymentów
```

### Jak sprawdzić status eksperymentu

```python
# Zasób experiment — status eksperymentu:
# 2 = ENABLED    — trwa
# 4 = HALTED     — zatrzymany
# 5 = PROMOTED   — promowany (wynik wdrożony)
# 7 = INITIATED  — zainicjowany
# 8 = GRADUATED  — zakończony z wynikiem

result = ctx.client.query("""
SELECT experiment.name, experiment.status, experiment.experiment_id
FROM experiment
""")
```

### Kiedy stosować

- **Analiza budżetów**: kampanie z `experiment_type = 4` + `cost = 0` → to martwe eksperymenty, **NIE liczyć w budżecie**, **NIE proponować wstrzymywania** jako optymalizacji
- **Raportowanie**: filtruj `campaign.experiment_type = 2` (BASE) jeśli chcesz tylko normalne kampanie
- **Diagnostyka**: enabled kampania z 0 spend → NAJPIERW sprawdź `experiment_type`, zanim zgłaszasz problem

## 12. Windows — encoding

**KAŻDY** skrypt musi zaczynać się od:
```python
import sys
sys.stdout.reconfigure(encoding='utf-8')
```

Uruchamiaj z: `PYTHONIOENCODING=utf-8 python -c "..."`

Bez tego polskie znaki (ą, ę, ź) crashują skrypt na Windows.
