# Keyword Planner API — dokumentacja

Reference API do Google Ads Keyword Planner. Czytaj gdy pracujesz z keyword research.

## 1. Połączenie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")

customer_id = ctx.account.id.replace('-', '')
kp_service = ctx.client._client.get_service('KeywordPlanIdeaService')
```

## 2. Import typów

```python
from google.ads.googleads.v23.services.types.keyword_plan_idea_service import (
    GenerateKeywordIdeasRequest,
    GenerateKeywordHistoricalMetricsRequest,
    KeywordSeed,
    UrlSeed,
    KeywordAndUrlSeed,
)
```

## 3. Typy seedów

| Input | Typ seeda | Kiedy |
|-------|-----------|-------|
| URL strony | `UrlSeed(url=...)` | Istniejące strony |
| Frazy | `KeywordSeed(keywords=[...])` | 3-10 fraz seed |
| URL + frazy | `KeywordAndUrlSeed(url=..., keywords=[...])` | Największa liczba propozycji |

**Nie mieszaj seedów** — użyj ALBO `keyword_seed`, ALBO `url_seed`, ALBO `keyword_and_url_seed` w jednym request.

## 4. GenerateKeywordIdeas (propozycje fraz)

```python
request = GenerateKeywordIdeasRequest(
    customer_id=customer_id,
    language='languageConstants/1030',  # ← sprawdź język konta!
    geo_target_constants=['geoTargetConstants/2616'],  # ← sprawdź geo konta!
    keyword_plan_network=2,
    page_size=100,
    keyword_and_url_seed=KeywordAndUrlSeed(url=top_url, keywords=top_terms),
)

response = kp_service.generate_keyword_ideas(request=request)
kp_results = response._response.results  # ← TYLKO pierwsza strona!
```

## 5. GenerateKeywordHistoricalMetrics (wolumeny dla znanych fraz)

Gdy masz listę fraz i chcesz tylko wolumeny (bez generowania nowych propozycji):

```python
request = GenerateKeywordHistoricalMetricsRequest(
    customer_id=customer_id,
    keywords=['fraza1', 'fraza2', 'fraza3'],
    language='languageConstants/1030',
    geo_target_constants=['geoTargetConstants/2616'],
    keyword_plan_network=2,
)

response = kp_service.generate_keyword_historical_metrics(request=request)
for r in response.results:
    m = r.keyword_metrics
    print(r.text, m.avg_monthly_searches, m.competition,
          m.low_top_of_page_bid_micros / 1e6, m.high_top_of_page_bid_micros / 1e6)
```

### Z zakresem dat (year_month_range)

Zagnieżdżone proto obiekty wymagają `client.get_type()` + `.CopyFrom()` (bo `use_proto_plus=False`):

```python
client = ctx.client._client

ym_start = client.get_type('YearMonth')
ym_start.year = 2025
ym_start.month = 5   # ← UWAGA: enum MonthOfYear, patrz sekcja 6

ym_end = client.get_type('YearMonth')
ym_end.year = 2026
ym_end.month = 4

request = client.get_type('GenerateKeywordHistoricalMetricsRequest')
request.customer_id = customer_id
request.keywords.extend(['fraza1', 'fraza2'])
request.language = 'languageConstants/1030'
request.geo_target_constants.append('geoTargetConstants/2616')
request.historical_metrics_options.year_month_range.start.CopyFrom(ym_start)
request.historical_metrics_options.year_month_range.end.CopyFrom(ym_end)

response = kp_service.generate_keyword_historical_metrics(request=request)
```

**KRYTYCZNE**: NIE twórz obiektów przez `YearMonth()` (callable) ani przez `type(client.get_type(...))()`. NIE próbuj `._pb` — nie istnieje z `proto_plus=False`. Jedyny działający wzorzec: `client.get_type('NazwaTypu')` + `.CopyFrom()` dla zagnieżdżania.

## 6. Metryki zwracane

| Pole | Opis |
|------|------|
| `r.text` | Fraza kluczowa |
| `m.avg_monthly_searches` | Średnia miesięczna liczba wyszukiwań |
| `m.competition` | Enum: 2=LOW, 3=MEDIUM, 4=HIGH |
| `m.competition_index` | 0-100 (im wyżej, tym większa konkurencja) |
| `m.low_top_of_page_bid_micros` | Min CPC za górę strony (w micros — dziel /1e6) |
| `m.high_top_of_page_bid_micros` | Max CPC za górę strony (w micros — dziel /1e6) |
| `m.monthly_search_volumes` | Lista z year, month, monthly_searches (trend) |

Month enum (MonthOfYear): 2=Sty, 3=Lut, 4=Mar, 5=Kwi, 6=Maj, 7=Cze, 8=Lip, 9=Sie, 10=Wrz, 11=Paz, 12=Lis, 13=Gru.

**UWAGA**: To enum, nie numer miesiąca! Styczeń = 2 (nie 1), Grudzień = 13 (nie 12). Dotyczy zarówno ustawiania `ym.month` jak i odczytywania `mv.month`.

```python
MONTH_NAMES = {2:'Sty', 3:'Lut', 4:'Mar', 5:'Kwi', 6:'Maj', 7:'Cze',
               8:'Lip', 9:'Sie', 10:'Wrz', 11:'Paz', 12:'Lis', 13:'Gru'}
```

## 7. Język konta — tabela ID

**PUŁAPKA**: ID języków w Keyword Planner to **NIE** locale codes. Sprawdź w tabeli!

| Język | ID | Resource name |
|-------|----|---------------|
| Polski | 1030 | `languageConstants/1030` |
| Angielski | 1000 | `languageConstants/1000` |
| Niemiecki | 1001 | `languageConstants/1001` |
| Czeski | 1021 | `languageConstants/1021` |
| Węgierski | 1018 | `languageConstants/1018` |
| Rumuński | 1032 | `languageConstants/1032` |
| Holenderski | 1010 | `languageConstants/1010` |
| Słowacki | 1033 | `languageConstants/1033` |

Jeśli nie znasz ID języka — odpytaj API:
```python
rows = ctx.client.query("""
SELECT language_constant.id, language_constant.name, language_constant.resource_name
FROM language_constant
WHERE language_constant.name = 'Polish'
""")
```

## 8. Geo targeting — tabela ID

| Kraj | ID | Resource name |
|------|----|---------------|
| Polska | 2616 | `geoTargetConstants/2616` |
| Niemcy | 2276 | `geoTargetConstants/2276` |
| UK | 2826 | `geoTargetConstants/2826` |
| Holandia | 2528 | `geoTargetConstants/2528` |
| Czechy | 2203 | `geoTargetConstants/2203` |
| Węgry | 2348 | `geoTargetConstants/2348` |
| Rumunia | 2642 | `geoTargetConstants/2642` |
| Słowacja | 2703 | `geoTargetConstants/2703` |

Dla miast/regionów — odpytaj API:
```python
rows = ctx.client.query("""
SELECT geo_target_constant.id, geo_target_constant.name,
       geo_target_constant.canonical_name, geo_target_constant.resource_name
FROM geo_target_constant
WHERE geo_target_constant.canonical_name LIKE '%Warszawa%'
""")
```

## 9. Enumy

### KeywordPlanNetwork
| Wartość | Nazwa |
|---------|-------|
| 2 | GOOGLE_SEARCH |
| 3 | GOOGLE_SEARCH_AND_PARTNERS |

### Competition
| Wartość | Nazwa |
|---------|-------|
| 0 | UNSPECIFIED |
| 1 | UNKNOWN |
| 2 | LOW |
| 3 | MEDIUM |
| 4 | HIGH |

## 10. Rate limiting — KRYTYCZNE

### Główna pułapka: `list(response)` = BURST RATE LIMIT

**`list(response)` NIGDY NIE UŻYWAJ!** Pager automatycznie pobiera wszystkie strony wyników — każda strona = osobny request do API wysyłany natychmiast. Przy 179 wynikach i page_size=50 = 4 requesty w <1s = instant rate limit.

**Prawidłowo:** czytaj TYLKO `response._response` (pierwszą stronę):
```python
response = kp_service.generate_keyword_ideas(request=request)
page = response._response        # ← pierwsza strona, 1 request
results = page.results            # ← lista wyników na tej stronie
next_token = page.next_page_token # ← token do następnej strony (lub pusty)
```

Jeśli potrzebujesz więcej stron — pobieraj ręcznie z `time.sleep(2)` między stronami.

### Oficjalne limity

| Limit | Wartość |
|-------|---------|
| **Keyword Planner** (GenerateKeywordIdeas, HistoricalMetrics, ForecastMetrics) | **1 req/s per CID i per developer token** |
| Rate limit enforcement | Token Bucket — **niezależnie per CID i per developer token** |
| Dzienne operacje (Explorer access) | 2 880/dzień (produkcja) |
| Dzienne operacje (Basic access) | 15 000/dzień |

### Dwa poziomy rate limit

Rate limit jest niezależnie na:
1. **Per CID** — każde konto ma swój bucket
2. **Per Developer Token** — wspólny dla WSZYSTKICH kont na tym tokenie (cały MCC!)

Spalenie limitu na jednym koncie → rate limit na **wszystkich kontach** (ten sam developer token).

### Jak unikać problemów

1. **NIGDY `list(response)`** — zawsze `response._response.results`
2. **page_size=100** — większa strona = mniej requestów
3. **Min 2s między requestami** KP (nawet do różnych CID!)
4. **Łącz frazy** w jeden request — `KeywordSeed(keywords=[...])` przyjmuje wiele
5. **Nieudane requesty LICZĄ SIĘ** — nie retry'uj agresywnie
6. **Cache wyniki** — KP dane odświeżają się raz na miesiąc
7. **1 request na ścieżkę** — zbierz wszystkie seedy i wyślij w jednym zapytaniu

### Retry z backoff

```python
import time

def keyword_ideas_safe(kp_service, request, max_retries=3):
    """Wykonaj request z retry. ZAWSZE czytaj tylko pierwszą stronę."""
    for attempt in range(max_retries):
        try:
            response = kp_service.generate_keyword_ideas(request=request)
            return response._response.results  # ← TYLKO pierwsza strona!
        except Exception as e:
            if '429' in str(e) or 'exhausted' in str(e).lower():
                wait = 5 * (attempt + 1)
                print(f'Rate limit — czekam {wait}s... (próba {attempt+1}/{max_retries})')
                time.sleep(wait)
            else:
                raise
    raise RuntimeError('Keyword Planner: rate limit. Spróbuj za minutę.')
```

## 11. Pułapki — kompletna lista

- **`list(response)` = CRASH** — pager robi burst requestów → instant rate limit. ZAWSZE `response._response.results`
- **Rate limit per developer token** — spalenie na jednym koncie blokuje WSZYSTKIE konta
- **Polski to 1030, NIE 1045** — 1045 to locale code, nie Google Ads language constant
- **`get_type('GenerateKeywordIdeasRequest')` NIE DZIAŁA** z `use_proto_plus=False` — importuj bezpośrednio
- **Zagnieżdżone proto (YearMonth itp.)**: ZAWSZE `client.get_type('YearMonth')` + `.CopyFrom()`. NIE: `YearMonth()`, `type(...)()`, `._pb`. Patrz sekcja 5
- **MonthOfYear enum ≠ numer miesiąca**: Sty=2, Lut=3, ..., Gru=13. Dotyczy ustawiania i odczytywania
- **Micros**: `low_top_of_page_bid_micros` i `high_top_of_page_bid_micros` w micros — dziel /1e6
- **Waluta**: CPC jest w walucie konta — sprawdź `ctx.account.currency`
- **Seed**: podaj min 1 keyword lub URL. Więcej seedów = lepsze propozycje
- **`page_size=100`** — ustaw na max żeby zmieścić wyniki w 1 stronie
- **Nie mieszaj seedów**: użyj ALBO `keyword_seed`, ALBO `url_seed`, ALBO `keyword_and_url_seed` — NIE dwa naraz
- **PMax search terms**: `_by_conversion_date` NIE DZIAŁA z `campaign_search_term_view` — engine obsługuje automatycznie
- **Keyword Planner zwraca max 12 miesięcy** historii
