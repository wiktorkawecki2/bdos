---
description: Analiza kanałów PMax — gdzie idą wydatki (Shopping, Search, Display, YouTube, Gmail, Discover), landing pages, red flagi
---

Analiza kanałów kampanii Performance Max — rozbij wydatki na kanały, znajdź problemy, sprawdź landing pages.

## Wymagana wiedza

- **Mapowanie kanałów PMax**: knowledge-scripts.md § "PMax — mapowanie kanałów"
- **Red flagi PMax**: knowledge-pmax-shopping.md (kanibalizacja, zasoby, budżet na Display/Video)
- **Kontekst konta**: `ctx.context` — cel, target ROAS/CPA, preferencje

## WAŻNE — ograniczenia i pułapki

- `segments.ad_using_product_data` jest **NIEKOMPATYBILNY** z `_by_conversion_date` — używaj `metrics.conversions` i `metrics.conversions_value`
- `landing_page_view` jest **NIEKOMPATYBILNY** z `_by_conversion_date` — używaj standardowych `metrics.conversions`
- Konwersje w breakdownie kanałów NIE są by conversion time (ograniczenie API dla podziału wg kanałów) — **poinformuj o tym użytkownika**
- **`client.query()` zwraca enumy jako lowercase** — użyj `.upper()` przed lookup w CHANNEL_MAP
- **NIGDY nie filtruj kampanii po nazwie** — zawsze po campaign ID

## 3 typy kampanii PMax

| Typ | Jak rozpoznać po breakdownie | Oczekiwanie |
|-----|------------------------------|-------------|
| **Feed-only** | Shopping > 90%, brak/min Display+YouTube | OK. Jeśli Display/YouTube się pojawi → auto-assety |
| **No-feed** | Shopping = 0% | Search + Demand Gen + YouTube. Brak reklam produktowych |
| **Full PMax** | Shopping > 0% + Display/YouTube > 0% | Ryzyko kanibalizacji. Shopping < 50% = red flag |

## Flow — 4 kroki

### Krok 1 — Listing PMax z typem

**Jeden skrypt** pobiera listę kampanii PMax + od razu robi breakdown kanałów dla wszystkich, żeby określić typ. Wyniki prezentujesz użytkownikowi jako tabelkę.

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
from datetime import date, timedelta
from collections import defaultdict

ctx = connect("ALIAS")
print(ctx.context)

end = date.today() - timedelta(days=1)
start = end - timedelta(days=29)

# 1) Breakdown kanałów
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

# 2) Atrybucja konwersji — engaged-view (wideo) vs kliknięcia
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

# 3) Wyniki
for cid in sorted(camp_channels.keys(), key=lambda x: sum(c["cost"] for c in camp_channels[x].values()), reverse=True):
    channels = camp_channels[cid]
    total_cost = sum(c["cost"] for c in channels.values())
    total_conv = sum(c["conversions"] for c in channels.values())
    total_cv = sum(c["conv_value"] for c in channels.values())
    roas = (total_cv / total_cost * 100) if total_cost > 0 else 0

    shopping_cost = channels.get("Shopping", {}).get("cost", 0) + channels.get("Shopping Partners", {}).get("cost", 0)
    shopping_pct = (shopping_cost / total_cost * 100) if total_cost > 0 else 0

    if shopping_pct > 90:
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

    top = sorted(channels.items(), key=lambda x: x[1]["cost"], reverse=True)[:3]
    top_str = " | ".join(f"{n} {c['cost']/total_cost*100:.0f}%" for n, c in top)

    print(f"ID:{cid} | {camp_names[cid]:45s} | {camp_type:10s} | koszt: {total_cost:>10.2f} | conv: {total_conv:>6.1f} | ROAS: {roas:>5.0f}% | {ev_str} | {top_str}")
```

**Prezentuj użytkownikowi jako tabelkę markdown:**

| # | Kampania | Typ | Koszt 30d | Conv | ROAS | Engaged-view | Top kanały |
|---|----------|-----|----------|------|------|-------------|------------|
| 1 | Feed \| WM \| N | feed-only | 19 882 | 526 | 613% | 3 (0,6%) | Shopping 90% \| Dyn.Remarket. 9% |
| 2 | PM \| Sales \| V2 | full PMax | 2 796 | 78 | 8 427% | 71 (36%) ⚠ | Search 46% \| Shopping 34% \| YouTube 17% |

**Engaged-view** = użytkownik obejrzał 10+ sekund wideo, NIE kliknął w reklamę, ale skonwertował w ciągu 3 dni. Google liczy to jako pełną konwersję w PMax, nadmuchując wyniki kampanii z YouTube.

**Engaged-view > 10%** → oznacz ⚠ i poinformuj: "X% konwersji to engaged-view (obejrzenie wideo bez kliknięcia). Te konwersje prawdopodobnie wydarzyłyby się bez PMax. ROAS po odjęciu engaged-view to Y%."

**Zapytaj:** "Chcesz sprawdzić kanały szczegółowo lub przeanalizować na jakie strony docelowe PMax wysyła ruch?"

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

**Feed-only:**
- Shopping dominuje → OK
- Display/YouTube > 2-5% → auto-assety, poinformuj
- Dynamic Remarketing to normalna część feed-only (reklamy produktowe w sieci reklamowej)

**No-feed:**
- Search powinien ciągnąć wyniki
- YouTube/Display > 30% bez konwersji → marnowanie budżetu
- Demand Gen z konwersjami → OK, to normalne
- Zaproponuj osobne kampanie Search + GDN jeśli ROAS daleko od celu

**Full PMax:**
- Shopping < 50% → zasoby przejmują budżet, rozważ usunięcie
- Search > Shopping → kanibalizacja Search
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

## Prezentacja wyników

- **Krok 1**: tabelka z listą kampanii + typ + top kanały → użytkownik wybiera
- **Krok 2**: szczegółowa tabelka kanałów per kampania → analiza + red flagi
- **Krok 3**: propozycja landing pages → użytkownik decyduje
- **Poinformuj** że konwersje w breakdownie kanałów NIE są by conversion time (ograniczenie API dla podziału wg kanałów)
- **Odnieś do kontekstu konta** — target ROAS/CPA, preferencje, sezonowość
- **Proponuj konkretne działania** — "usuń zasoby" / "wyklucz brand" / "rozważ powrót do PLA"
