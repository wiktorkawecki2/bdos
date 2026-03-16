---
description: Analiza kanałów PMax — gdzie idą wydatki (Shopping, Search, Display, YouTube, Gmail, Discover), landing pages, red flagi
---

Analiza kanałów kampanii Performance Max — rozbij wydatki na kanały, znajdź problemy, sprawdź landing pages.

## Wymagana wiedza

- **Mapowanie kanałów PMax**: knowledge-scripts.md § "PMax — mapowanie kanałów"
- **Red flagi PMax**: knowledge-pmax-shopping.md (kanibalizacja, zasoby, budżet na Display/Video)
- **Kontekst konta**: `ctx.context` — cel, target ROAS/CPA, preferencje, sezonowość. Odnieś ROAS per kanał do target ROAS konta. Respektuj preferencje (np. "nie chce YouTube w PMax" → flaguj wydatki na YT). W komentarzach uwzględnij sezonowość z `get_seasonality_insights()`

## WAŻNE — ograniczenia i pułapki

- `segments.ad_using_product_data` jest **NIEKOMPATYBILNY** z `_by_conversion_date` — używaj `metrics.conversions` i `metrics.conversions_value`
- `landing_page_view` jest **NIEKOMPATYBILNY** z `_by_conversion_date` — używaj standardowych `metrics.conversions`
- Konwersje w breakdownie kanałów NIE są by conversion time (ograniczenie API dla podziału wg kanałów) — **poinformuj o tym użytkownika**
- **`client.query()` zwraca enumy jako lowercase** — użyj `.upper()` przed lookup w CHANNEL_MAP
- **NIGDY nie filtruj kampanii po nazwie** — zawsze po campaign ID

## 3 typy kampanii PMax — klasyfikacja po ZASOBACH (nie po wydatkach!)

**KRYTYCZNE**: Typ kampanii określamy na podstawie **zasobów kreatywnych w asset group**, NIE na podstawie procentów wydatków per kanał. Kampania feed-only może mieć Shopping < 90% bo Google zaczął wydawać w innych kanałach — i to jest właśnie red flag do wyłapania.

| Typ | Jak rozpoznać | Oczekiwanie |
|-----|---------------|-------------|
| **Feed-only** | Brak zasobów kreatywnych: `marketing_image`, `square_marketing_image`, `portrait_marketing_image`, `youtube_video`. Mogą być minimalne opisy/nagłówki (Google wymusza) | Shopping dominuje. Jeśli Display/YouTube się pojawi → red flag (wyciek, auto-assety) |
| **No-feed** | Brak produktów (Shopping = 0% w breakdownie kanałów) | Search + Demand Gen + YouTube. Brak reklam produktowych |
| **Full PMax** | Ma zasoby kreatywne (images/video) + produkty (Shopping > 0%) | Ryzyko kanibalizacji. Shopping < 50% = zasoby przejmują budżet |

**Zasoby kreatywne** = `field_type` w: `marketing_image`, `square_marketing_image`, `portrait_marketing_image`, `youtube_video`, `logo`. Jeśli kampania ma JAKIKOLWIEK z tych typów → to NIE jest feed-only.

## Flow — 4 kroki

### Krok 1 — Listing PMax z typem (klasyfikacja po zasobach)

**Jeden skrypt** pobiera: 1) zasoby kreatywne per kampania (typ), 2) breakdown kanałów, 3) engaged-view. Typ kampanii = zasoby, NIE procent Shopping.

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
from datetime import date, timedelta
from collections import defaultdict

ctx = connect("ALIAS")
print(ctx.context)

end = date.today() - timedelta(days=1)
start = end - timedelta(days=29)

# 1) Zasoby kreatywne per kampania — to określa typ (feed-only vs full)
CREATIVE_TYPES = {"marketing_image", "square_marketing_image", "portrait_marketing_image", "youtube_video", "logo"}
r_assets = ctx.engine.execute(entity="pmax_assets", metrics=[], filters=["campaign_status = ENABLED"])
camp_has_creatives = defaultdict(set)  # campaign_name -> set of creative field_types
for row in r_assets.data:
    ft = row.get("field_type", "")
    if ft in CREATIVE_TYPES:
        camp_has_creatives[row.get("campaign", "")].add(ft)

# 2) Breakdown kanałów
gaql = f"""
SELECT
  campaign.id, campaign.name,
  segments.ad_network_type, segments.ad_using_product_data,
  metrics.cost_micros, metrics.clicks, metrics.impressions,
  metrics.conversions, metrics.conversions_value
FROM campaign
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND campaign.status = 'ENABLED'
  AND metrics.cost_micros > 0
  AND segments.date BETWEEN '{start}' AND '{end}'
"""
rows = ctx.client.query(gaql)

CHANNEL_MAP = {
    ("SEARCH", True): "Shopping", ("SEARCH", False): "Search",
    ("SEARCH_PARTNERS", True): "Shopping Partners", ("SEARCH_PARTNERS", False): "Search Partners",
    ("CONTENT", True): "Dynamic Remarketing", ("CONTENT", False): "Display",
    ("YOUTUBE", True): "YouTube", ("YOUTUBE", False): "YouTube",
    ("GMAIL", True): "Gmail", ("GMAIL", False): "Gmail",
    ("DISCOVER", True): "Discover", ("DISCOVER", False): "Discover",
}

camp_channels = defaultdict(lambda: defaultdict(lambda: {"clicks": 0, "cost": 0.0, "conversions": 0.0, "conv_value": 0.0}))
camp_names = {}
camp_ids = {}

for r in rows:
    cid = str(r.get("id", "?"))
    name = r.get("name", "?")
    camp_names[cid] = name
    camp_ids[name] = cid
    net = r.get("ad_network_type", "UNKNOWN").upper()
    product = r.get("ad_using_product_data", False)
    channel = CHANNEL_MAP.get((net, product), f"{net}({product})")
    ch = camp_channels[cid][channel]
    ch["clicks"] += r.get("clicks", 0)
    ch["cost"] += r.get("cost", 0)
    ch["conversions"] += r.get("conversions", 0)
    ch["conv_value"] += r.get("conversions_value", 0)

# 3) Atrybucja konwersji — engaged-view (wideo) vs kliknięcia
# Engaged-view = użytkownik obejrzał 10s+ wideo, NIE kliknął, ale skonwertował w ciągu 3 dni
# Google liczy to jako pełną konwersję w PMax — nadmuchuje wyniki kampanii z YouTube
gaql_ev = f"""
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
  AND segments.date BETWEEN '{start}' AND '{end}'
"""
rows_ev = ctx.client.query(gaql_ev)

# Enumy: unknown/1 = kliknięcie, impression/2 = view-through (zobaczył, nie kliknął),
#         engaged_view/4 = obejrzał 10s+ wideo, nie kliknął
NON_CLICK_TYPES = {"impression", "2", "engaged_view", "4"}

camp_ev = defaultdict(lambda: {"click_conv": 0.0, "click_val": 0.0, "ev_conv": 0.0, "ev_val": 0.0})
for r in rows_ev:
    cid = str(r.get("id", "?"))
    event = str(r.get("conversion_attribution_event_type", "")).lower()
    conv = r.get("all_conversions", 0)
    val = r.get("all_conversions_value", 0)
    if event in NON_CLICK_TYPES:
        camp_ev[cid]["ev_conv"] += conv
        camp_ev[cid]["ev_val"] += val
    else:
        camp_ev[cid]["click_conv"] += conv
        camp_ev[cid]["click_val"] += val

# 4) Klasyfikacja i wyniki
for cid in sorted(camp_channels.keys(), key=lambda x: sum(c["cost"] for c in camp_channels[x].values()), reverse=True):
    channels = camp_channels[cid]
    total_cost = sum(c["cost"] for c in channels.values())
    total_conv = sum(c["conversions"] for c in channels.values())
    total_cv = sum(c["conv_value"] for c in channels.values())
    roas = (total_cv / total_cost * 100) if total_cost > 0 else 0

    shopping_cost = channels.get("Shopping", {}).get("cost", 0) + channels.get("Shopping Partners", {}).get("cost", 0)
    shopping_pct = (shopping_cost / total_cost * 100) if total_cost > 0 else 0

    # Typ kampanii na podstawie ZASOBÓW, nie wydatków
    name = camp_names[cid]
    has_creatives = bool(camp_has_creatives.get(name))
    if shopping_pct == 0 and not has_creatives:
        camp_type = "no-feed"
    elif not has_creatives:
        camp_type = "feed-only"
    elif shopping_pct == 0:
        camp_type = "no-feed"
    else:
        camp_type = "full PMax"

    # Engaged-view info (konwersje po obejrzeniu wideo, bez kliknięcia)
    ev = camp_ev.get(cid, {})
    ev_conv = ev.get("ev_conv", 0)
    ev_val = ev.get("ev_val", 0)
    all_conv_ev = ev_conv + ev.get("click_conv", 0)
    ev_pct = (ev_conv / all_conv_ev * 100) if all_conv_ev > 0 else 0
    ev_str = f"engaged-view: {ev_conv:.0f} ({ev_pct:.0f}%)" if ev_conv > 0 else "engaged-view: 0"

    creatives_str = ",".join(sorted(camp_has_creatives.get(name, set()))) or "brak"
    top = sorted(channels.items(), key=lambda x: x[1]["cost"], reverse=True)[:3]
    top_str = " | ".join(f"{n} {c['cost']/total_cost*100:.0f}%" for n, c in top)

    print(f"ID:{cid} | {name:45s} | {camp_type:10s} | koszt: {total_cost:>10.2f} | conv: {total_conv:>6.1f} | ROAS: {roas:>5.0f}% | {ev_str} | zasoby: {creatives_str} | {top_str}")
```

**Prezentuj użytkownikowi jako tabelkę markdown:**

| # | Kampania | Typ | Koszt 30d | Conv | ROAS | Engaged-view | Top kanały |
|---|----------|-----|----------|------|------|-------------|------------|
| 1 | Feed \| WM \| N | feed-only | 19 882 | 526 | 613% | 3 (0,6%) | Shopping 90% \| Dyn.Remarket. 9% |
| 2 | PM \| Sales \| V2 | full PMax | 2 796 | 78 | 8 427% | 71 (36%) ⚠ | Search 46% \| Shopping 34% \| YouTube 17% |

**Zapytaj:** "Chcesz sprawdzić kanały szczegółowo lub przeanalizować na jakie strony docelowe PMax wysyła ruch?"

### Krok 1b — Engaged-view (ZAWSZE osobna sekcja)

**ZAWSZE prezentuj engaged-view jako osobną sekcję** z opisem nad tabelką. Nawet jeśli żadna kampania nie przekracza 10% — pokaż top 5 z najwyższym EV%.

**Opis nad tabelką (OBOWIĄZKOWY — zawsze taki sam tekst):**

> **Engaged-view — konwersje bez kliknięcia w reklamę**
>
> Gdy PMax wyświetla reklamy wideo (YouTube), Google liczy tzw. engaged-view: użytkownik obejrzał 10+ sekund wideo, **nie kliknął**, ale dokonał zakupu w ciągu 3 dni. Google zalicza to jako pełną konwersję kampanii PMax.
>
> Problem: te konwersje prawdopodobnie wydarzyłyby się bez reklamy wideo — klient i tak planował zakup. Engaged-view sztucznie zawyża ROAS kampanii. Kolumna „Real ROAS" pokazuje ROAS po odjęciu tych konwersji.

**Tabelka (ZAWSZE po opisie):**

| Konto | Kampania | Typ | Koszt | ROAS | EV conv | EV % | Real ROAS |
|-------|----------|-----|------:|-----:|--------:|-----:|----------:|
| furnipol-uk | London V2 | full | 2 792 | 8 156% | 56 | **31%** ⚠ | 6 968% |
| gmoto.sk | PM NF RE | no-feed | 295 EUR | 1 056% | 38 | **21%** ⚠ | 585% |

**Reguły:**
- **EV > 10%** → oznacz ⚠ w tabelce. To kampanie gdzie ROAS jest istotnie zawyżony
- **EV > 25%** → dodaj komentarz: "Ponad 1/4 konwersji to engaged-view — realny ROAS kampanii jest znacznie niższy"
- Nawet EV < 10% — pokaż w tabelce jeśli kampania ma EV > 0, żeby użytkownik widział pełny obraz
- Jeśli **żadna** kampania nie ma EV > 0 — napisz: "Brak konwersji engaged-view na tym koncie — wszystkie konwersje są po kliknięciu."

### Krok 2 — Szczegółowy breakdown kanałów

Dla wybranych kampanii pokaż **pełną tabelkę kanałów per kampania**. Dane masz już z kroku 1 (camp_channels). Jeśli użytkownik chciał inne konto/okres — odpytaj ponownie.

**Prezentuj per kampania:**

**Feed | WM | N — feed-only**

| Kanał | Koszt | % | Klik. | Conv | Wartość | ROAS |
|-------|------:|--:|------:|-----:|--------:|-----:|
| Shopping | 17 897 | 90% | 17 547 | 460 | 104 832 | 586% |
| Dynamic Remarketing | 1 778 | 9% | 4 078 | 41 | 10 541 | 593% |
| YouTube | 169 | 0,9% | 418 | 3 | 486 | 288% |

**Analiza + red flagi** na podstawie danych — odnieś ROAS per kanał do targetu konta.

### Krok 3 — Red flagi per typ

**Feed-only (brak zasobów kreatywnych):**
- Shopping dominuje → OK, tak powinno być
- **Dynamic Remarketing** = reklamy produktowe w sieci reklamowej → **normalne dla feed-only**, ale ZAWSZE informuj użytkownika ile wydaje na DynRemarketing i jaki ma tam ROAS (pokazuj w tabelce)
- **Display/YouTube/Discover/Search > 0% → RED FLAG: wyciek budżetu!** Kampania bez zasobów nie powinna wydawać na te kanały. Google auto-generuje zasoby — poinformuj użytkownika
- **Kluczowa flaga**: feed-only z Shopping + DynRemarketing < 90% = wyciek na inne kanały

**No-feed (brak produktów):**
- Search powinien ciągnąć wyniki
- YouTube/Display > 30% bez konwersji → marnowanie budżetu
- Demand Gen z konwersjami → OK, to normalne
- Zaproponuj osobne kampanie Search + GDN jeśli ROAS daleko od celu

**Full PMax (ma zasoby + produkty):**
- Shopping < 50% → zasoby przejmują budżet, rozważ usunięcie zasobów graficznych/wideo
- Search > Shopping → kanibalizacja Search — rozważ feed-only
- Display/YouTube > 30% bez konwersji → usuń zasoby graficzne/wideo

### Krok 4 — Landing pages (opcjonalnie)

**Po prezentacji kanałów zapytaj:** "Chcesz przeanalizować na jakie strony docelowe PMax wysyła ruch?"

Jeśli tak — użyj **campaign ID** (nie nazwy!) z kroku 1:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
from datetime import date, timedelta
from collections import defaultdict

ctx = connect("ALIAS")

end = date.today() - timedelta(days=1)
start = end - timedelta(days=29)

campaign_ids = [CAMPAIGN_IDS]
campaign_filter = ", ".join(f"'{cid}'" for cid in campaign_ids)

gaql = f"""
SELECT
  campaign.name,
  segments.ad_network_type,
  landing_page_view.unexpanded_final_url,
  metrics.cost_micros,
  metrics.clicks,
  metrics.conversions,
  metrics.conversions_value
FROM landing_page_view
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND campaign.id IN ({campaign_filter})
  AND metrics.clicks > 0
  AND segments.date BETWEEN '{start}' AND '{end}'
"""

rows = ctx.client.query(gaql)

pages = defaultdict(lambda: {"clicks": 0, "cost": 0.0, "conversions": 0.0, "conv_value": 0.0, "networks": set()})
for r in rows:
    url = r.get("unexpanded_final_url", "?")
    p = pages[url]
    p["clicks"] += r.get("clicks", 0)
    p["cost"] += r.get("cost", 0)
    p["conversions"] += r.get("conversions", 0)
    p["conv_value"] += r.get("conversions_value", 0)
    p["networks"].add(r.get("ad_network_type", "?"))

print(f"\n{'URL':<70} {'Koszt':>8} {'Klik':>5} {'Conv':>5} {'Wartosc':>9} {'Sieci'}")
print("-" * 110)
for url, d in sorted(pages.items(), key=lambda x: x[1]["cost"], reverse=True)[:30]:
    short_url = url.replace("https://", "").replace("http://", "")[:69]
    nets = ", ".join(sorted(d["networks"]))
    print(f"{short_url:<70} {d['cost']:>8.2f} {d['clicks']:>5} {d['conversions']:>5.1f} {d['conv_value']:>9.2f} {nets}")
```

**Red flagi landing pages:**
- **Strona główna z dużym kosztem** → PMax nie targetuje konkretnych produktów/kategorii
- **URL-e z 0 konwersji i dużym kosztem** → sprawdź jakość strony
- **Dużo URL-i z małym ruchem** → PMax rozrzuca budżet
- **URL-e z sieci CONTENT/YOUTUBE** → Display/Video wysyła na te strony — czy sensowne?

## Prezentacja wyników — OBOWIĄZKOWA kolejność sekcji

Przy prezentacji wyników **ZAWSZE** pokazuj te sekcje w tej kolejności:

1. **Lista kampanii PMax** — tabelka z typem (po zasobach), kosztem, ROAS, top kanałami
2. **Engaged-view** — ZAWSZE osobna sekcja z opisem + tabelka (krok 1b). Nawet jeśli EV = 0 — napisz że brak
3. **Wycieki feed-only** — kampanie feed-only wydające poza Shopping + DynRemarketing
4. **Feed-only z DynRemarketing** — ile wydają na remarketing dynamiczny i jaki tam ROAS
5. **Pozostałe problemy** — niski ROAS, 0 konwersji, kanibalizacja Search>Shopping
6. **Szczegółowy breakdown** — per kampania, na życzenie użytkownika
7. **Landing pages** — opcjonalnie, na życzenie

- **Poinformuj** że konwersje w breakdownie kanałów NIE są by conversion time (ograniczenie API)
- **Odnieś do kontekstu konta** — target ROAS/CPA, preferencje, sezonowość
- **Proponuj konkretne działania** — "usuń zasoby" / "wyklucz brand" / "rozważ powrót do PLA"
