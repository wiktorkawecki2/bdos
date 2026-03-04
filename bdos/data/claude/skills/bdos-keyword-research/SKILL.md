---
description: Keyword research — propozycje słów kluczowych, wolumeny, stawki CPC z Google Keyword Planner
---

Research słów kluczowych przez Google Ads Keyword Planner API — analiza pokrycia fraz, optymalizacja feedu, poszukiwanie nowych możliwości.

## Wymagana wiedza

- **Keyword Planner API**: knowledge-keyword-planner.md (połączenie, typy seedów, metryki, rate limiting, pułapki)
- **Dane z konta**: `engine.execute()` — CLAUDE.md ściągawka API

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
> 3. **Rozpoznawalność marki vs konkurencja** — jak Twoja marka wypada na tle konkurencji? Porównam liczbę wyszukiwań Twojej marki z wybranymi konkurentami (12 miesięcy). Wynik: wykres + tabelka z udziałami i trendem.
>
> 4. **Indywidualny research** — szukasz fraz dla nowej usługi, produktu lub strony? Powiedz mi co planujesz, a ja zbiorę dane z Keyword Planner.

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

## Ścieżka 3: Rozpoznawalność marki vs konkurencja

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

## Ścieżka 4: Indywidualny research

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

## Prezentacja wyników

**ZAWSZE** prezentuj w tabelce. Sortuj po wolumenie (malejąco). Podawaj walutę konta.

```
| Fraza | Vol/mies | Konkurencja | CPC min | CPC max |
|-------|----------|-------------|---------|---------|
| panele podlogowe | 22 200 | HIGH | 0.45 PLN | 1.82 PLN |
```
