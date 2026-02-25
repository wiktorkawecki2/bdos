---
description: Keyword research — propozycje słów kluczowych, wolumeny, stawki CPC z Google Keyword Planner
---

Research słów kluczowych przez Google Ads Keyword Planner API — analiza pokrycia fraz, optymalizacja feedu, poszukiwanie nowych możliwości.

## KROK 0 — Przeczytaj dokumentację API (OBOWIĄZKOWE)

**ZANIM napiszesz zapytanie**, przeczytaj `bdos/data/knowledge-scripts.md` — wzorzec `connect()`, pułapki, SCHEMA.

## Konta w systemie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias})")
```

## Wybór ścieżki

Zapytaj użytkownika **które konto**, a potem zaproponuj **4 ścieżki**:

> **Keyword Research — co chcesz zbadać?**
>
> 1. **Pokrycie kampanii Search** — czy Twoje kampanie Search dobrze pokrywają frazy, na które prowadzą reklamy? Sprawdzę strony docelowe, wyszukiwane hasła i propozycje z Keyword Planner. Wynik: lista nowych słów kluczowych do dodania.
>
> 2. **Pokrycie kampanii PMax / Shopping** — czy tytuły i opisy produktów są dobrze zoptymalizowane pod zapytania użytkowników? Sprawdzę search terms PMax, strony docelowe i porównam z KP. Wynik: rekomendacje zmian w tytułach/opisach produktów w feedzie.
>
> 3. **Indywidualny research** — szukasz fraz dla nowej usługi, produktu lub strony? Powiedz mi co planujesz, a ja zbiorę dane z Keyword Planner.
>
> 4. **Rozpoznawalność marki vs konkurencja** — jak Twoja marka wypada na tle konkurencji? Porównam liczbę wyszukiwań Twojej marki z wybranymi konkurentami (12 miesięcy). Wynik: wykres + tabelka z udziałami i trendem.

---

## Ścieżka 1: Pokrycie kampanii Search

**Cel:** Sprawdzić czy kampanie Search dobrze pokrywają zapytania użytkowników — porównując search terms i landing pages z propozycjami z Keyword Planner.

### Procedura

**Krok 1 — Zbierz dane z konta (2 zapytania):**

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
```

a) **Search terms** — co wpisują użytkownicy (ostatnie 30 dni):
```python
st_result = ctx.engine.execute(
    entity='search_terms',
    metrics=['cost', 'clicks', 'impressions', 'conversions', 'conv_value'],
    filters=['cost > 0'],
    days=30, sort='clicks desc', limit=500,
)
```

**UWAGA: limit=500, nie 100!** Przy kontach lokalnych (geo na miasto) frazy mają po 1-2 kliknięcia. Limit=100 obcina długi ogon i gap analysis nie widzi fraz, które broad match już łapie.

b) **Landing pages** — na jakie strony prowadzą reklamy:
```python
from datetime import date, timedelta
end = date.today() - timedelta(days=1)
start = end - timedelta(days=30)
lp_rows = ctx.client.query(f"""SELECT
  campaign.name, campaign.advertising_channel_type,
  landing_page_view.unexpanded_final_url,
  metrics.clicks, metrics.cost_micros, metrics.conversions
FROM landing_page_view
WHERE campaign.advertising_channel_type = 'SEARCH'
  AND metrics.clicks > 0
  AND segments.date BETWEEN '{start}' AND '{end}'
ORDER BY metrics.clicks DESC
LIMIT 30
""")
```

**Krok 2 — Keyword Planner (1 request!):**

Wyciągnij unikalne landing page URLs z Search kampanii. Wybierz top 3-5 stron po klikach. Użyj `KeywordAndUrlSeed` z URL strony + top search terms jako seedy:

```python
customer_id = ctx.account.id.replace('-', '')
kp_service = ctx.client._client.get_service('KeywordPlanIdeaService')
from google.ads.googleads.v23.services.types.keyword_plan_idea_service import (
    GenerateKeywordIdeasRequest, KeywordAndUrlSeed,
)

# Seed: URL najważniejszej strony + top search terms z niej
top_url = 'https://...'  # top landing page po klikach
top_terms = ['fraza1', 'fraza2', 'fraza3']  # top search terms z tej strony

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

**Krok 3 — Analiza gap (porównanie):**

Porównaj propozycje KP z **search terms** z konta:
- Frazy KP z wolumenem > 0, których **NIE MA** wśród search terms → **GAP = potencjalne nowe słowa kluczowe**
- Frazy KP pokrywające się z istniejącymi search terms → **OK, pokryte**
- Search terms z kosztem > 0 i 0 konwersji, wyglądające na konkurencję lub nietrafione → **do wykluczenia**

**Krok 4 — Prezentacja:**

Pokaż w tabelce:
1. **Nowe frazy do dodania** — z KP, których nie widać w search terms, posortowane po wolumenie, z sugestią kampanii/grupy
2. **Frazy do wykluczenia** — konkurencja, błędne trafienia z search terms
3. **Już pokryte** — krótkie podsumowanie co działa dobrze (search terms pokrywające propozycje KP)

---

## Ścieżka 2: Pokrycie kampanii PMax / Shopping

**Cel:** Sprawdzić czy tytuły i opisy produktów w feedzie są zoptymalizowane pod zapytania, które generują ruch.

### Procedura

**Krok 1 — Zbierz dane PMax/Shopping:**

a) **PMax search terms** — jakie zapytania wyzwalają reklamy:
```python
pmax_st = ctx.engine.execute(
    entity='pmax_search_terms',
    metrics=['impressions', 'clicks', 'cost', 'conversions', 'conv_value'],
    filters=['clicks > 0'],
    days=30, sort='clicks desc', limit=500,
)
```

b) **Landing pages PMax/Shopping:**
```python
lp_rows = ctx.client.query(f"""SELECT
  campaign.name, campaign.advertising_channel_type,
  landing_page_view.unexpanded_final_url,
  metrics.clicks, metrics.cost_micros, metrics.conversions
FROM landing_page_view
WHERE campaign.advertising_channel_type IN ('PERFORMANCE_MAX', 'SHOPPING')
  AND metrics.clicks > 0
  AND segments.date BETWEEN '{start}' AND '{end}'
ORDER BY metrics.clicks DESC
LIMIT 30
""")
```

c) **Kategorie produktowe** (jeśli Shopping/PMax z feedem):
```python
cat_rows = ctx.client.query(f"""SELECT
  campaign.name,
  segments.product_type_l1, segments.product_type_l2,
  segments.product_title,
  metrics.clicks, metrics.cost_micros,
  metrics.conversions, metrics.conversions_value
FROM shopping_performance_view
WHERE metrics.clicks > 0
  AND segments.date BETWEEN '{start}' AND '{end}'
ORDER BY metrics.clicks DESC
LIMIT 50
""")
```

**Krok 2 — Keyword Planner:**

Użyj top landing pages z PMax/Shopping jako UrlSeed:
```python
from google.ads.googleads.v23.services.types.keyword_plan_idea_service import (
    GenerateKeywordIdeasRequest, UrlSeed,
)

request = GenerateKeywordIdeasRequest(
    customer_id=customer_id,
    language='languageConstants/1030',
    geo_target_constants=['geoTargetConstants/2616'],
    keyword_plan_network=2,
    page_size=100,
    url_seed=UrlSeed(url='https://sklep.example.com/kategoria'),
)

response = kp_service.generate_keyword_ideas(request=request)
kp_results = response._response.results
```

**Krok 3 — Analiza gap feedu:**

Porównaj:
- **KP propozycje z wolumenem** vs **tytuły produktów w feedzie** (z shopping_performance_view)
- **PMax search terms** vs **tytuły produktów** — czy tytuł zawiera frazy, które generują ruch?
- Frazy z KP, które **NIE pojawiają się** w tytułach produktów → rekomendacja zmiany tytułu

**Krok 4 — Prezentacja:**

1. **Rekomendacje zmian tytułów** — produkt + aktualny tytuł + sugerowane frazy do włączenia
2. **Rekomendacje zmian opisów** — frazy z KP z wolumenem, które warto dodać do opisu
3. **Nowe kategorie/produkty** — frazy z KP z wolumenem, dla których brak produktów w feedzie

**UWAGA:** Zmiany tytułów i opisów wymagają edycji w **feedzie produktowym** (Google Merchant Center), nie w Google Ads. Poinformuj użytkownika, że rekomendacje dotyczą feedu.

---

## Ścieżka 3: Indywidualny research

**Cel:** Użytkownik chce zbadać nowy obszar — nowa usługa, nowy produkt, nowa strona.

### Procedura

**Krok 1 — Zapytaj użytkownika:**

> Co chcesz zbadać? Podaj jedno z:
> - **URL strony** — przeskanuję stronę i zaproponuję frazy
> - **Frazy seed** — 3-5 fraz opisujących usługę/produkt, a ja rozwinę listę
> - **Opis usługi/produktu** — opowiedz co oferujesz, a ja dobiorę frazy

Ustal też:
- **Język** — w jakim języku szukają klienci?
- **Geo** — jaki rynek? (Polska, konkretne miasto, inny kraj?)

**Krok 2 — Keyword Planner:**

W zależności od inputu użytkownika:

| Input | Typ seeda | Uwagi |
|-------|-----------|-------|
| URL strony | `UrlSeed` | Najlepsza opcja dla istniejących stron |
| Frazy seed | `KeywordSeed` | 3-10 fraz, im więcej tym lepsze propozycje |
| URL + frazy | `KeywordAndUrlSeed` | Największa liczba propozycji |
| Opis słowny | → zamień na frazy seed | Claude dobiera frazy z opisu |

```python
# Przykład: URL + frazy użytkownika
from google.ads.googleads.v23.services.types.keyword_plan_idea_service import (
    GenerateKeywordIdeasRequest, KeywordAndUrlSeed,
)

request = GenerateKeywordIdeasRequest(
    customer_id=customer_id,
    language='languageConstants/...',   # ← wg języka użytkownika
    geo_target_constants=['geoTargetConstants/...'],  # ← wg rynku
    keyword_plan_network=2,
    page_size=100,
    keyword_and_url_seed=KeywordAndUrlSeed(
        url='https://strona-uzytkownika.pl/nowa-usluga',
        keywords=['fraza1', 'fraza2', 'fraza3'],
    ),
)

response = kp_service.generate_keyword_ideas(request=request)
kp_results = response._response.results
```

**Krok 3 — Prezentacja:**

Sortuj po wolumenie malejąco. Pogrupuj tematycznie. Zasugeruj:
1. **Strukturę kampanii** — jakie grupy reklam / kampanie stworzyć
2. **Typy dopasowania** — exact + phrase jako para (broad TYLKO po pytaniu!)
3. **Estymację kosztów** — szacunkowy budżet dzienny na bazie CPC z KP
4. **Priorytet** — które frazy dodać jako pierwsze (vol × intencja)

---

## Ścieżka 4: Rozpoznawalność marki vs konkurencja

**Cel:** Porównać liczbę wyszukiwań marki użytkownika z markami konkurentów — share of search jako proxy rozpoznawalności.

### Procedura

**Krok 1 — Zbierz marki do porównania:**

Sprawdź czy konto ma zapisanych konkurentów w profilu:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
competitors = ctx.account.profile.competitors
if competitors:
    print(f"Zapisani konkurenci: {', '.join(competitors)}")
else:
    print("Brak zapisanych konkurentów dla tego konta.")
```

**Jeśli `competitors` jest puste** — zapytaj użytkownika:

> Podaj **nazwę swojej marki** oraz **2-5 marek konkurencji** do porównania.
> Przykład: moja marka: „Media Expert", konkurencja: „RTV Euro AGD", „Neonet", „Komputronik"

**Po zebraniu marek zaproponuj zapisanie** w profilu konta:

> Chcesz zapisać tych konkurentów w konfiguracji konta? Następnym razem nie będę pytać.

Jeśli tak — zapisz przez `registry.save_account()` (dodaj do `profile.competitors`).

**Jeśli `competitors` jest wypełnione** — pokaż zapisaną listę i zapytaj:

> Mam zapisanych konkurentów: {lista}. Używam ich, czy chcesz zmienić?

**Krok 2 — Pobierz dane z Keyword Planner:**

Połącz markę użytkownika + marki konkurentów w jedną listę fraz. Jeden request:

```python
customer_id = ctx.account.id.replace('-', '')
kp_service = ctx.client._client.get_service('KeywordPlanIdeaService')
from google.ads.googleads.v23.services.types.keyword_plan_idea_service import (
    GenerateKeywordHistoricalMetricsRequest,
)

# Wszystkie marki w jednym requeście
all_brands = ['moja marka', 'konkurent 1', 'konkurent 2']

request = GenerateKeywordHistoricalMetricsRequest(
    customer_id=customer_id,
    keywords=all_brands,
    language='languageConstants/1030',  # ← sprawdź język konta!
    geo_target_constants=['geoTargetConstants/2616'],  # ← sprawdź geo konta!
    keyword_plan_network=2,
)

response = kp_service.generate_keyword_historical_metrics(request=request)
```

**Krok 3 — Przygotuj dane:**

Month enum w KP API: 2=Sty, 3=Lut, 4=Mar ... 13=Gru.

```python
MONTH_NAMES = {2:'Sty', 3:'Lut', 4:'Mar', 5:'Kwi', 6:'Maj', 7:'Cze',
               8:'Lip', 9:'Sie', 10:'Wrz', 11:'Paz', 12:'Lis', 13:'Gru'}

brand_data = {}
for r in response.results:
    m = r.keyword_metrics
    months, volumes = [], []
    for mv in m.monthly_search_volumes:
        label = f"{MONTH_NAMES.get(mv.month, '?')}\n{mv.year}"
        months.append(label)
        volumes.append(mv.monthly_searches)
    brand_data[r.text] = {'months': months, 'volumes': volumes, 'avg': m.avg_monthly_searches}
```

**Krok 4 — Wykres (matplotlib):**

**WAŻNE:** Marki mogą mieć bardzo różne wolumeny (np. 5M vs 100K). Dlatego **podziel na panele wg skali**:
- **Panel 1** — marki z avg >= 1M (skala w milionach)
- **Panel 2** — marki z avg < 1M (skala w tysiącach)

Jeśli wszystkie marki mieszczą się w jednej skali — jeden panel wystarczy.

Na każdym panelu:
- Linia z markerami dla każdej marki
- Etykiety wartości na punktach (np. „4.1M", „165K")
- Oś Y od 0
- Tytuł: „Liczba wyszukiwań w Google — [duże/mniejsze] marki ([kraj], [rok])"

```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

big = {b: d for b, d in brand_data.items() if d['avg'] >= 1_000_000}
small = {b: d for b, d in brand_data.items() if d['avg'] < 1_000_000}

n_panels = (1 if big else 0) + (1 if small else 0)
fig, axes = plt.subplots(n_panels, 1, figsize=(14, 5 * n_panels), squeeze=False)

panel = 0
for group, label, fmt in [(big, 'duze marki', 'M'), (small, 'mniejsze marki', 'K')]:
    if not group:
        continue
    ax = axes[panel][0]
    for brand, data in group.items():
        ax.plot(data['months'], data['volumes'], marker='o', linewidth=2.5, markersize=7, label=brand)
        for i, v in enumerate(data['volumes']):
            txt = f'{v/1e6:.1f}M' if fmt == 'M' else f'{v/1e3:.0f}K'
            ax.annotate(txt, (data['months'][i], v), textcoords="offset points",
                       xytext=(0, 12), ha='center', fontsize=8, fontweight='bold')
    ax.set_title(f'Liczba wyszukiwan w Google — {label}', fontsize=14, fontweight='bold')
    ax.set_ylabel('Wyszukiwania / miesiac')
    ax.legend(fontsize=11, loc='upper left')
    ax.grid(True, alpha=0.3)
    ax.set_ylim(bottom=0)
    panel += 1

plt.tight_layout(h_pad=3)
chart_path = 'brand_awareness_chart.png'
plt.savefig(chart_path, dpi=150, bbox_inches='tight', facecolor='white')
plt.close()
```

Po zapisaniu wykresu **otwórz go automatycznie**: `start "" "{chart_path}"` (Windows) lub `open "{chart_path}"` (Mac).

**Krok 5 — Tabelka + analiza:**

Prezentuj w terminalu:

1. **Tabelka miesięczna** — wolumeny per marka per miesiąc + średnia
2. **Share of search** — udział % każdej marki w łącznych wyszukiwaniach (avg)
3. **Trend** — porównaj ostatnie 3 mies. vs pierwsze 3 mies. (% zmiana)

```
| Marka          | Sty  | Lut  | ... | Gru  | Avg/mies    | Trend  |
|----------------|------|------|-----|------|-------------|--------|
| media expert   | 5.0M | 4.1M | ... | 7.5M | 5 000 000   | ↑ +34% |

Share of search:
  media expert    67.5% ██████████████████
  rtv euro agd    30.2% ████████
  neonet           2.2% █
```

**Krok 6 — Interpretacja:**

Podsumuj kluczowe wnioski:
- Kto dominuje w wyszukiwaniach (nr 1 pod względem wolumenu)
- Czy marka użytkownika rośnie czy maleje na tle konkurencji
- Sezonowość — kiedy peak (typowo Black Friday, święta w retail)
- Czy share of search jest stabilny czy się zmienia

**UWAGA:** Keyword Planner zwraca **max 12 miesięcy** historii. Poinformuj użytkownika o tym ograniczeniu.

---

## Referencyjna dokumentacja API

### Połączenie z Keyword Planner

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")

customer_id = ctx.account.id.replace('-', '')
kp_service = ctx.client._client.get_service('KeywordPlanIdeaService')
```

### Import typów

```python
from google.ads.googleads.v23.services.types.keyword_plan_idea_service import (
    GenerateKeywordIdeasRequest,
    GenerateKeywordHistoricalMetricsRequest,
    KeywordSeed,
    UrlSeed,
    KeywordAndUrlSeed,
)
```

### Wolumeny dla konkretnych fraz (Historical Metrics)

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

### Metryki zwracane

| Pole | Opis |
|------|------|
| `r.text` | Fraza kluczowa |
| `m.avg_monthly_searches` | Średnia miesięczna liczba wyszukiwań |
| `m.competition` | Enum: 2=LOW, 3=MEDIUM, 4=HIGH |
| `m.competition_index` | 0-100 (im wyżej, tym większa konkurencja) |
| `m.low_top_of_page_bid_micros` | Min CPC za górę strony (w micros — dziel /1e6) |
| `m.high_top_of_page_bid_micros` | Max CPC za górę strony (w micros — dziel /1e6) |
| `m.monthly_search_volumes` | Lista z year, month, monthly_searches (trend) |

### Język konta — tabela ID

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

### Geo targeting — tabela ID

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

### Enumy

#### KeywordPlanNetwork
| Wartość | Nazwa |
|---------|-------|
| 2 | GOOGLE_SEARCH |
| 3 | GOOGLE_SEARCH_AND_PARTNERS |

#### Competition
| Wartość | Nazwa |
|---------|-------|
| 0 | UNSPECIFIED |
| 1 | UNKNOWN |
| 2 | LOW |
| 3 | MEDIUM |
| 4 | HIGH |

## Rate limiting — KRYTYCZNE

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

## Prezentacja wyników

**ZAWSZE** prezentuj w tabelce. Sortuj po wolumenie (malejąco). Podawaj walutę konta.

```
| Fraza | Vol/mies | Konkurencja | CPC min | CPC max |
|-------|----------|-------------|---------|---------|
| panele podlogowe | 22 200 | HIGH | 0.45 PLN | 1.82 PLN |
```

## Pułapki

- **`list(response)` = CRASH** — pager robi burst requestów → instant rate limit. ZAWSZE `response._response.results`
- **Rate limit per developer token** — spalenie na jednym koncie blokuje WSZYSTKIE konta
- **Polski to 1030, NIE 1045** — 1045 to locale code, nie Google Ads language constant
- **`get_type('GenerateKeywordIdeasRequest')` NIE DZIAŁA** z `use_proto_plus=False` — importuj bezpośrednio
- **Micros**: `low_top_of_page_bid_micros` i `high_top_of_page_bid_micros` w micros — dziel /1e6
- **Waluta**: CPC jest w walucie konta — sprawdź `ctx.account.currency`
- **Seed**: podaj min 1 keyword lub URL. Więcej seedów = lepsze propozycje
- **`page_size=100`** — ustaw na max żeby zmieścić wyniki w 1 stronie
- **Nie mieszaj seedów**: użyj ALBO `keyword_seed`, ALBO `url_seed`, ALBO `keyword_and_url_seed` — NIE dwa naraz
- **PMax search terms**: `_by_conversion_date` NIE DZIAŁA z `campaign_search_term_view` — engine obsługuje automatycznie
