# Wiedza ekspercka — Diagnostyka i analiza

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

## Geo target constants

Aby zdekodować ID lokalizacji → nazwa, użyj `GeoTargetConstantService` lub sprawdź po nazwie kampanii.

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

Wynik: **8 kanałów** (Shopping, Search, Search Partners, Display, Dynamic Remarketing, YouTube, Gmail, Discover)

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

Mapowanie kanałów dla landing pages (uproszczone — brak `ad_using_product_data`):

| ad_network_type | Kanał |
|---|---|
| SEARCH | Shopping + Search |
| SEARCH_PARTNERS | Search Partners |
| CONTENT | Display + Remarketing |
| YOUTUBE | YouTube |
| GMAIL | Gmail |
| DISCOVER | Discover |

**Uwaga:** `campaign.advertising_channel_type` musi być w SELECT, bo jest w WHERE.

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

Zasób `campaign_search_term_view` udostępnia wyszukiwania użytkowników z kampanii PMax. Działa analogicznie do `search_term_view` dla kampanii Search.

```sql
SELECT
  campaign_search_term_view.search_term,
  campaign.name,
  metrics.impressions,
  metrics.clicks,
  metrics.cost_micros,
  metrics.conversions,
  metrics.conversions_value
FROM campaign_search_term_view
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND segments.date DURING LAST_30_DAYS
  AND metrics.impressions > 0
ORDER BY metrics.conversions_value DESC
```

**Uwagi:**
- Można filtrować po `campaign.name`, `campaign.id`, `campaign.advertising_channel_type`
- Daje pełne metryki (impressions, clicks, cost, conversions, value)
- Przydatne do analizy luk: jakie zapytania łapie PMax, a nie mają dedykowanej kampanii Search
- Zasób `campaign_search_term_insight` wymaga filtra po pojedynczym `campaign_search_term_insight.campaign_id` — mniej wygodny

## Rozpoznawanie kampanii brandowych

Kampanię Brand rozpoznajemy wieloetapowo — żaden sygnał sam w sobie nie jest 100% pewny, ale razem dają pewność:

1. **Nazwa kampanii** — zawiera słowo "brand", "B1", "SmartBrand" lub podobne. To najsilniejszy sygnał, ale nie zawsze jednoznaczny.
2. **Typ kampanii** — Brand to ZAWSZE kampania Search. PMax, Shopping, DG, Display — to nie są kampanie brandowe (nawet jeśli łapią ruch brandowy).
3. **Współczynnik konwersji** — kampanie Brand mają z reguły najwyższy Conv.Rate i ROAS na koncie (użytkownicy szukają marki → wysoka intencja zakupu). Jeśli kampania Search ma ROAS 3-10x wyższy niż inne — to silny sygnał Brand.
4. **Słowa kluczowe** — pasują do nazwy domeny, nazwy sklepu lub nazwy marki. Np. dla sklepu `dobrehaki.pl` keywords to: "dobre haki", "dobrehaki", "dobrehaki.pl", "dobre haki pl". Zweryfikuj porównując keywords z:
   - Domeną w URL reklam (final_url)
   - Nazwą firmy/marki widoczną na stronie docelowej

**Algorytm klasyfikacji:**
- Jeśli nazwa kampanii zawiera "brand/Brand/B1" + typ = Search → **Brand** (pewność wysoka)
- Jeśli typ = Search + ROAS >3x średniej konta + keywords = nazwa domeny → **Brand** (pewność wysoka)
- Jeśli tylko nazwa zawiera "brand" ale typ ≠ Search → **nie klasyfikuj jako Brand**, zaznacz wątpliwość

**Dlaczego to ważne:** kampanie Brand zawyżają średni ROAS konta. Przy analizie ZAWSZE oddzielaj wyniki Brand od non-Brand, żeby widzieć prawdziwy obraz efektywności kampanii pozyskujących nowy ruch.

## Analiza kampanii brandowych — podejście

Kampanie brandowe (Brand) **zawsze mają wysoki ROAS** — to oczywiste i nie stanowi odkrycia. Nie należy ich chwalić za sam ROAS. Zamiast tego:

1. **Porównuj brand period-over-period** (m/m, YoY) — czy ruch brandowy rośnie czy spada?
2. **Spadek ruchu brandowego** = poważny sygnał ostrzegawczy (spadek świadomości marki, konkurencja przejmuje)
3. **Wzrost ruchu brandowego** przy rosnących wydatkach na non-brand = zdrowy efekt (non-brand buduje świadomość → więcej brandowych wyszukiwań)
4. **Metryki do śledzenia:** kliknięcia, impressions, IS (impression share), koszt. Nie ROAS.
5. **Benchmark:** brand IS powinien być >90%. Poniżej = konkurencja licytuje na Twój brand

## Pola wymagające uwagi

- `campaign_criterion.type` w protobuf to `type_` (z podkreślnikiem) — Python rezerwuje `type`
- Gdy filtrujesz po polu w WHERE, musi być też w SELECT
- Protobuf `use_proto_plus=False`: pola enum zwracają int, trzeba mapować ręcznie w ENUM_MAPS (client.py)

## Tworzenie kampanii — wymagane pola

### contains_eu_political_advertising (wymagane od API v23)
Pole enum wymagane przy tworzeniu kampanii w UE. **Nie boolean** — wartość int:
- `0` = UNSPECIFIED (API odrzuci)
- `1` = UNKNOWN
- `2` = CONTAINS_EU_POLITICAL_ADVERTISING
- `3` = DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING ← **zwykle ta wartość**

```python
camp_create.contains_eu_political_advertising = 3  # DOES_NOT_CONTAIN
```

### Temporary resource names (batch mutate)
Przy tworzeniu kampanii z budżetem i grupami reklam w jednym batch mutate, używaj ujemnych temp ID:
- Budget: `-1`, Campaign: `-2`, Ad Groups: `-3`, `-4`, `-5`, ...
- Linkuj przez `service.campaign_path(customer_id, "-2")` itp.

### Budżet — ZAWSZE indywidualny, startowy 30% średniej
- **`explicitly_shared = False`** — zawsze ustawiaj przy tworzeniu budżetu. Domyślnie API tworzy budżet wspólny (`True`), co jest złe dla nowych kampanii.
- **Nie można zmienić `explicitly_shared` po utworzeniu** — jeśli budżet jest wspólny, trzeba stworzyć nowy indywidualny i przepiąć kampanię.
- **Początkowy budżet = 30% średnich dziennych wydatków** per kampania na koncie (kampanie Search, ENABLED, ostatnie 30 dni). Zaczynamy od małych budżetów, skalujemy po zebraniu danych.
- Obliczenie: suma(cost) / dni / liczba_kampanii * 0.3

### RSA — struktura reklam
- **ZAWSZE 4 opisy** (descriptions) — nie 2, nie 3.
- **Wzorzec 4 opisów:**
  1. Opis produktowy z nazwą sklepu
  2. Asortyment / oferta
  3. Social proof / jakość / opinie klientów
  4. CTA emocjonalny / materiały / okazja (prezent, na co dzień)
- **Max 90 znaków** na opis — sprawdzaj długość przed wysłaniem.
- **RSA można edytować** — użyj `AdService.MutateAds` z update + FieldMask (`responsive_search_ad.descriptions`, `responsive_search_ad.headlines`). Nie trzeba usuwać i tworzyć od nowa.

### RSA — zasady tworzenia treści
- **Sprawdź stronę docelową** — przed pisaniem reklamy pobierz treści ze strony, na którą prowadzi reklama. Nazwy produktów, USP, ton komunikacji — z landing page.
- **Sprawdź istniejące RSA** z konta + assety PMax — dopasuj styl i ton do tego co już działa.
- **NIE pisz o dostawie, cenach, progach darmowej wysyłki** — te dane się zmieniają, reklama zostanie z nieaktualną informacją. Chyba że użytkownik wyraźnie poprosi.
- **NIE przypinaj nagłówków ani opisów** (pinned_field) — chyba że użytkownik wyraźnie poprosi.
- **Poprawna gramatyka i polskie znaki** — ZAWSZE sprawdzaj: ą, ę, ś, ć, ż, ź, ó, ł, ń. Nigdy "Pizamy" zamiast "Piżamy", nigdy "Miekkie" zamiast "Miękkie".
- **Title Case** — każde słowo z wielkiej litery, POZA spójnikami/przyimkami: "i", "w", "na", "z", "do", "od", "ze", "dla", "po", "o".

### Keywords — zasady dopasowania
- **Domyślnie: exact match + phrase match** — ZAWSZE dodawaj oba typy.
- **Broad match** — ZAWSZE pytaj użytkownika czy chce też wersję broad match. Nie zakładaj.
- Exact: `[bokserki męskie]`, Phrase: `"bokserki męskie"`, Broad: `bokserki męskie`

### GAQL — ograniczenia składni
- **Brak OR** — GAQL nie obsługuje operatora OR w WHERE. Rozwiązanie: osobne zapytania.
- **Brak `!=`** — GAQL nie obsługuje operatora `!=`. Rozwiązanie: `NOT IN ('wartość')` lub filtrowanie po stronie klienta.

## Strategia ustalania stawek — co sprawdzać

Przy każdej analizie kampanii **ZAWSZE sprawdź**:
1. **Jaka strategia** (`campaign.bidding_strategy_type`)
2. **Czy ma ustawiony cel** (target_roas / target_cpa) — i czy to celowe
3. **Faktyczny ROAS/CPA** z ostatnich 30 dni vs cel (jeśli ustawiony)
4. **Potencjał kampanii** — IS, LostRank, trend wydatków, wolumen konwersji

### Maximize Conversion Value / Maximize Conversions BEZ celu

Brak target ROAS/CPA **nie jest automatycznie problemem**. To może być świadoma decyzja:
- **Zbieranie danych** — nowa kampania bez historii, algorytm potrzebuje konwersji do nauki. Cel ustawia się po zebraniu danych.
- **Maksymalizacja widoczności** — świadome ryzyko większych wydatków w zamian za wolumen i dane.
- **Testowanie** — sprawdzenie ile algorytm jest w stanie wygenerować bez ograniczeń.

### Kiedy REKOMENDOWAĆ ustawienie celu

Nie mów "ustaw cel" — przeprowadź diagnostykę:
1. **Sprawdź aktualny ROAS/CPA** — jaki zwrot generuje kampania?
2. **Sprawdź potencjał** — IS, LostRank. Kampania z IS 10% ma potencjał wzrostu. Kampania z IS 80% raczej nie.
3. **Sprawdź trend** — ROAS rośnie czy spada? Koszt rośnie bez wzrostu konwersji?
4. **Oceń ryzyko** — ile kampania wydaje vs ile zwraca. ROAS < 200% przy braku celu = kampania traci i nie ma mechanizmu obronnego.
5. **Kontekst produktu** — zapytaj użytkownika o specyfikę (sezonowość, marże, cel biznesowy).

Dopiero po tej analizie rekomenduj: "Kampania X wydała Y, ROAS Z%, IS W% — brak celu oznacza że algorytm nie ma limitu. Przy tym potencjale/braku potencjału warto ustawić target ROAS na poziomie..."

### Problemy ze strategiami
- **Target ROAS/CPA za agresywny** — kampania przestaje wydawać (zbyt restrykcyjny cel). Sprawdź czy wydaje >80% budżetu.
- **Target ROAS/CPA za luźny** — kampania wydaje ale ROAS/CPA gorszy niż powinien.
- **Zmiana strategii** — po zmianie daj algorytmowi 2-3 tygodnie na naukę. Nie oceniaj od razu.

### Query do sprawdzenia
```sql
SELECT
  campaign.id,
  campaign.name,
  campaign.status,
  campaign.bidding_strategy_type,
  campaign.maximize_conversion_value.target_roas,
  campaign.maximize_conversions.target_cpa_micros,
  campaign.target_roas.target_roas,
  campaign.target_cpa.target_cpa_micros
FROM campaign
WHERE campaign.status = 'ENABLED'
```

### Jak ustawić target ROAS via API
```python
service = ctx.client._client.get_service('CampaignService')
operation = ctx.client._client.get_type('CampaignOperation')
campaign = operation.update
campaign.resource_name = service.campaign_path(customer_id, campaign_id)
campaign.maximize_conversion_value.target_roas = 5.0  # 500%
operation.update_mask.CopyFrom(
    field_mask_pb2.FieldMask(paths=['maximize_conversion_value.target_roas'])
)
service.mutate_campaigns(customer_id=customer_id, operations=[operation])
```

### Konwersje — ZAWSZE by conversion time
- Używaj `metrics.conversions_by_conversion_date` i `metrics.conversions_value_by_conversion_date`
- NIE `metrics.conversions` / `metrics.conversions_value` (te są by click time)
- Wymaga `segments.date` w zapytaniu

## Obszary do uzupełnienia

- **CPA / ROAS / CTR** — progi referencyjne per branża i typ kampanii
- **Lost Impression Share** — diagnostyka budżetowa i rankingowa (search_lost_is_budget, search_lost_is_rank)
- **Quality Score** — analiza komponentów (expected_ctr, ad_relevance, landing_page_experience)
- **Search Partners** — kiedy warto wyłączyć, jak mierzyć wpływ
- **Search terms waste** — automatyczna identyfikacja marnowanych fraz, progi kosztu bez konwersji
- **Priorytetyzacja** — jak ważyć problemy (high/medium/low) na podstawie wpływu finansowego
- **Tracking** — weryfikacja poprawności śledzenia konwersji, rozbieżności GA4 vs Google Ads
