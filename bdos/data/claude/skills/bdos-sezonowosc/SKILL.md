---
description: Analiza sezonowości — czy wydajemy odpowiednio w tym miesiącu, per product type, brand i produkt
---

Analiza sezonowości konta Google Ads — odpowiada na pytanie: **czy wydajemy odpowiednie kwoty w tym miesiącu?**

Porównuje bieżące wydatki z historycznym wzorcem sezonowym na 4 poziomach:
0. **Kampanie** (pełne konto) — porównanie per kampania, totals z campaigns entity
1. **Product types** (l1 > l2) — rozkład wydatków per typ produktu z feeda
2. **Brands** — rozkład per marka produktu z feeda
3. **Produkty** (item_id) — drill-down do konkretnych wariantów z problemami

**Totals z campaigns** (pełne konto), warstwy produktowe z `shopping_performance`. Moduł zwraca `coverage` — ile % wydatków/wartości konta pokrywają dane produktowe. Reszta to Search, Display, YouTube itp.

**DLACZEGO PRODUKTY, NIE TYLKO KAMPANIE**: Struktura kampanii zmienia się w ciągu roku — produkty przechodzą między kampaniami, kampanie się dzielą i łączą. Product type, brand i item_id są stabilne. Ale **warstwa kampaniowa** daje kontekst — widać Search brand, PMax no-feed i inne kampanie których nie ma w danych produktowych.

## Wymagana wiedza

- **Dane**: `engine.execute()` — CLAUDE.md ściągawka API
- **Sezonowość**: `get_seasonality_insights()` z `bdos.core.onboarding` — komunikaty w języku klienta
- **Kontekst konta**: `ctx.context` — cel, target ROAS/CPA, preferencje, reguły

## Konta w systemie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias})")
```

Zapytaj użytkownika które konto analizować (pokaż **nazwy** kont, NIE aliasy).

## Procedura

### Krok 1 — Przegląd 13 miesięcy + zapis sezonowości

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
from bdos.tools.seasonality import monthly_overview
ctx = connect("alias-konta")
ov = monthly_overview(ctx)
for m in ov['months']:
    cur = ' <--' if m['is_current'] else ''
    print(f"{m['label']:>10}  klik={m['clicks']:>7,}  koszt={m['cost']:>9,.0f}  wart={m['conv_value']:>10,.0f}  ROAS={m['roas']:>6,.0f}%{cur}")
print(f"\nSezonowość zapisana: {ov['saved']}")
```

Pokaż użytkownikowi tabelkę 13 miesięcy — kliknięcia, koszt, wartość, ROAS. Bieżący miesiąc oznacz jako niepełny. Moduł automatycznie zapisuje sezonowość do profilu konta (`seasonality` + `last_year_monthly`).

**Prezentacja** — opisz wzorzec sezonowy w języku klienta:
- Które miesiące są najlepsze/najgorsze (po wartości)
- Czy teraz jesteśmy w szczycie, dołku, czy na wznoszącej
- Co było w następnym miesiącu ub.r. — czy nadchodzi wzrost czy spadek

**NIGDY nie pokazuj surowych indeksów** (108%, 200%) — pisz kwotami: "w grudniu wartość skoczyła do 85 000 PLN, w styczniu spadła do 42 000 PLN"

### Krok 2 — Analiza 30 dni vs ub.r. + warstwa kampanii

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
from bdos.tools.seasonality import analyze
ctx = connect("alias-konta")
r = analyze(ctx)
t = r['totals']
pt = r['product_totals']
cov = r['coverage']
print(f"Okres: {r['period_start']} do {r['period_end']} ({r['period_days']}d)")
print(f"Ub.r.: {r['ly_start']} do {r['ly_end']}")
print(f"\n=== PEŁNE KONTO (campaigns) ===")
print(f"Teraz: {t['cur_clicks']:,} klik, {t['cur_cost']:,.0f} koszt, {t['cur_conv']:.1f} conv, {t['cur_value']:,.0f} wart")
print(f"Ub.r.: {t['ly_clicks']:,} klik, {t['ly_cost']:,.0f} koszt, {t['ly_conv']:.1f} conv, {t['ly_value']:,.0f} wart")
print(f"\n=== DANE PRODUKTOWE (shopping_performance) ===")
print(f"Teraz: {pt['cur_clicks']:,} klik, {pt['cur_cost']:,.0f} koszt, {pt['cur_value']:,.0f} wart")
print(f"Pokrycie: {cov['cost_pct']}% wydatków, {cov['value_pct']}% wartości")
print(f"\n=== KAMPANIE ({len(r['campaigns'])}) ===")
for c in r['campaigns'][:15]:
    ly_roas = f"{c['ly_roas']:.0f}%" if c['ly_cost'] > 0 else '---'
    print(f"  {c['name'][:45]:<47} koszt={c['cur_cost']:>7,.0f} wart={c['cur_value']:>8,.0f} ROAS={c['cur_roas']:>6,.0f}% | ub.r. koszt={c['ly_cost']:>7,.0f} wart={c['ly_value']:>8,.0f} ROAS={ly_roas}")
print(f"\nTypes: {len(r['types'])} | Brands: {len(r['brands'])}")
print(f"Underspend: {len(r['items_underspend'])} | Waste: {len(r['items_waste'])} | Top: {len(r['items_top'])}")
```

Moduł `analyze(ctx)` porównuje ostatnie 30 dni (do wczoraj) z tym samym okresem rok temu. Okresy zawsze wyrównane.

**Struktura wyniku `analyze()`:**
- `r['totals']` — **pełne konto** z campaigns entity (clicks, cost, conv, value — cur i ly). To się zgadza z panelem Google Ads
- `r['product_totals']` — totale z shopping_performance (tylko dane produktowe z feeda)
- `r['coverage']` — `cost_pct` i `value_pct` — ile % wydatków/wartości konta pokrywają dane produktowe
- `r['campaigns']` — lista kampanii z porównaniem (cur vs ly): `id`, `name`, `type`, `cur_clicks`, `cur_cost`, `cur_conv`, `cur_value`, `cur_roas`, `ly_clicks`, `ly_cost`, `ly_conv`, `ly_value`, `ly_roas`
- `r['types']`, `r['brands']`, `r['items_*']` — warstwy produktowe (z shopping_performance)

**Prezentacja:**

1. **Podsumowanie KPI** — z `r['totals']` (pełne konto). ROAS, wydatki, wartość vs ub.r.
2. **Pokrycie** — ile danych produktowych pokrywa. Np: *"Dane produktowe pokrywają 42% wydatków konta. Reszta to Search, Display i YouTube — widoczne w warstwie kampanii."*
3. **Warstwa kampanii** — tabelka z porównaniem per kampania. Pokaż kampanie z wydatkami teraz LUB w ub.r. Zaznacz nowe kampanie (brak ub.r.) i wygaszone (brak teraz). Ta warstwa tłumaczy rozbieżności między danymi produktowymi a pełnym kontem

**Kontekst konta — OBOWIĄZKOWY:**
- Sprawdź `ctx.context` — preferencje, reguły, target ROAS/CPA
- **NIGDY nie pokazuj surowych indeksów** — pisz kwotami i językiem klienta

### Krok 3 — Warstwa 1: Product types

Dane w `r['types']` — lista dict z kluczami: `name`, `cur_clicks`, `cur_cost`, `cur_value`, `cur_roas`, `ly_clicks`, `ly_cost`, `ly_value`.

Lookahead w `r['types_lookahead']` — klucze: `name`, `ly_clicks`, `ly_value`, `nly_clicks`, `nly_value`, `trend` (UP/DOWN/FLAT).

**UWAGA**: `shopping_performance` nie obsługuje konwersji by conversion time. **Nad pierwszą tabelką napisz:** *"Na poziomie produktów konwersje by conversion time nie są dostępne."*

Dla każdego typu porównaj:
- **Kliknięcia MTD** i **koszt MTD** — ile ruchu generujemy i za ile
- **Wartość MTD** — ile zarabiamy
- **Ten sam miesiąc ub.r.** — kliknięcia, koszt, wartość (benchmark sezonowy)
- **ROAS teraz** — czy to się opłaca

**Prezentacja — tabelka z kwotami (ZAWSZE kliknięcia + koszt + wartość):**

| Product type | Klik. | Koszt | Wartość | ROAS | Ub.r. klik. | Ub.r. koszt | Ub.r. wartość | Ub.r. ROAS | Ocena |
|---|---|---|---|---|---|---|---|---|---|
| rolety > elektryczne | 1 200 | 2 025 PLN | 16 280 PLN | 804% | 300 | 359 PLN | 1 007 PLN | 281% | nowy hit, ROAS 3x lepszy |
| rolety > rzymskie | 650 | 925 PLN | 2 030 PLN | 219% | 2 100 | 3 533 PLN | 16 767 PLN | 475% | 3x mniej kliknięć, ROAS spadł |

**Ocena per typ** — logika:
- Porównaj kliknięcia, koszt i wartość MTD (× proj) z ub.r.
- Spadek kliknięć = mniejszy popyt lub gorsze pozycje (CPC wzrósł?)
- Spadek wartości przy tych samych kliknięciach = problem z konwersją (cena? strona?)
- Jeśli wydajemy a ub.r. wartość była 0 → nowy typ. Oceń po bieżącym ROAS
- Jeśli ub.r. wartość > 500 a teraz 0 wydatków → czerwona flaga
- Uwzględnij target ROAS/CPA konta przy ocenie

**Lookahead — następny miesiąc per product type:**

| Product type | Klik. mar ub.r. | Wartość mar ub.r. | Klik. kwi ub.r. | Wartość kwi ub.r. | Trend |
|-------------|----------------|------------------|----------------|------------------|-------|
| moskitiery > drzwi balk. | 400 | 5 683 PLN | 3 200 | 20 682 PLN | ↑ 8x więcej kliknięć, przygotuj budżety |

### Krok 4 — Warstwa 2: Brands (marki produktów)

Dane w `r['brands']` — ta sama struktura co types. Filtr: koszt MTD > 50 PLN lub wartość ub.r. > 300 PLN (już zastosowany w module).

Lookahead w `r['brands_lookahead']` — klucze: `name`, `ly_value`, `nly_value`, `direction` (UP/DOWN).

| Brand | Klik. | Koszt | Wartość | ROAS | Ub.r. klik. | Ub.r. koszt | Ub.r. wartość | Ub.r. ROAS |
|-------|-------|-------|---------|------|-------------|-------------|---------------|------------|

Marki pokazują inną perspektywę niż product types — np. typ "rolety > rzymskie" może mieć 3 marki z zupełnie różną sezonowością.

### Krok 5 — Warstwa 3: Produkty (item_id drill-down)

Gotowe listy w `r`:

**1. Niedowydatki** (`r['items_underspend']`) — klucze: `item_id`, `title`, `type`, `cur_clicks`, `cur_cost`, `ly_clicks`, `ly_cost`, `ly_value`:

| Produkt | Item ID | Klik. | Koszt | Ub.r. klik. | Ub.r. wartość | Problem |
|---------|---------|-------|-------|-------------|---------------|---------|
| Roleta Rzymska Ecru | variant_123 | 0 | 0 PLN | 120 | 1 612 PLN | top w ub.r., teraz 0 kliknięć |

**2. Wydatki bez konwersji** (`r['items_waste']`) — klucze: `item_id`, `title`, `cur_clicks`, `cur_cost`, `ly_value`:

| Produkt | Item ID | Klik. | Koszt | Ub.r. wartość | Problem |
|---------|---------|-------|-------|---------------|---------|
| Moskitiera jasny brąz | variant_456 | 85 | 152 PLN | 0 PLN | 152 PLN, 85 kliknięć, 0 konwersji |

**3. Top performers** (`r['items_top']`) — klucze: `item_id`, `title`, `cur_clicks`, `cur_cost`, `cur_value`, `cur_roas`:

| Produkt | Item ID | Koszt | Wartość | ROAS |
|---------|---------|-------|---------|------|
| Roleta Smart Thermo | variant_789 | 81 PLN | 2 778 PLN | 3 419% |

### Krok 6 — Podsumowanie i rekomendacje

Zbierz wnioski ze wszystkich warstw:

1. **Czy wydajemy odpowiednio?** — łączne wydatki MTD vs prognoza vs ub.r. (na poziomie konta)
2. **Które typy produktów wymagają korekty** — z kwotami (np. "rolety rzymskie: wydajemy 925 PLN MTD, w ub.r. ten typ zarobił 7 885 PLN")
3. **Które marki rosną/spadają** — z kwotami
4. **Co przygotować na następny miesiąc** — typy i marki z największą zmianą popytu w ub.r.
5. **Konkretne produkty do zbadania** — niedowydatki i marnotrawcy

**Rekomendacje z kwotami:**
- "Moskitiery na drzwi: w kwietniu ub.r. wartość skoczyła z 618 na 20 682 PLN. Upewnij się że kampanie z moskitierami mają odpowiedni budżet"
- "Rolety rzymskie: w ub.r. marzec to był top typ (7 885 PLN wartości). Teraz prognoza 3 930 PLN — sprawdź czy coś blokuje te produkty"

## Prezentacja wyników — zasady

1. **ZAWSZE kwoty, NIGDY procenty udziału.** Klient myśli w złotówkach
2. **ZAWSZE kliknięcia + koszt + wartość** — samo porównanie wartości nie mówi czy problem jest w ruchu (mniej kliknięć) czy w konwersji (te same kliknięcia, mniej sprzedaży)
3. **ROAS dla OBU okresów** — w tabelkach product types i brands ZAWSZE pokazuj ROAS teraz I ROAS ub.r. obok siebie. Bez tego nie widać czy efektywność rośnie czy spada
4. **Item ID przy produktach** — w tabelkach z konkretnymi produktami (underspend, waste, top) ZAWSZE pokazuj `item_id`. Użytkownik potrzebuje go do wyszukania produktu w feedzie/panelu
5. **Porównania z ub.r. w kwotami** — "w ub.r. ten typ miał 2 100 kliknięć i zarobił 16 767 PLN, teraz 650 kliknięć i 2 030 PLN"
6. **Rekomendacje z kwotami** — "moskitiery potrzebują więcej budżetu, w ub.r. kwiecień = 20 682 PLN"
7. **Nad tabelkami produktowymi**: *"Na poziomie produktów konwersje by conversion time nie są dostępne."* — bez dalszych wyjaśnień technicznych
8. **Sezonowość w języku klienta** — używaj `get_seasonality_insights()`, nie surowe indeksy
9. **Uwzględnij kontekst konta** — preferencje, target ROAS/CPA, reguły
10. **Zaznacz co nowe** — produkt/typ bez danych z ub.r. to nie problem. Oceń po bieżącym ROAS
11. **4 warstwy**: kampanie → product types → brands → produkty (drill-down)
12. **Waluta** z `account.currency` — NIE zgaduj
13. **KPI z `totals`** (pełne konto), warstwy produktowe z `product_totals` — informuj o pokryciu
14. **Warstwa kampanii** — pokaż porównanie per kampania, zaznacz nowe i wygaszone. Tłumaczy rozbieżność między danymi produktowymi a pełnym kontem

## Kiedy uruchamiać

- "Czy wydajemy odpowiednio?" / "analiza sezonowości" / "sezonowość konta"
- "Czy budżety pasują do sezonu?"
- "Co skalować w następnym miesiącu?"
- "Który product type powinienem zwiększyć?"
- "Analiza wydatków vs sezon" / "sezonowość produktów"
- Przed planowaniem budżetów na kolejny miesiąc
