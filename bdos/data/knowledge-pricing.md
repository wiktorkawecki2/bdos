# Wiedza ekspercka — Analiza cenowa (Price Panda)

## Źródło danych — jak działa Price Panda Pro

Price Panda Pro to Google Ads Script. Uruchamia się codziennie (lub na żądanie) i zapisuje do Google Sheets.

### 3 zakładki arkusza

1. **"Aktualne ceny"** — NADPISYWANA przy każdym uruchomieniu.
   - Ceny: regularna, promocyjna, efektywna (z Merchant Center API)
   - Metryki: KUMULATYWNE za ostatnie `LOOKBACK_DAYS` (domyślnie 45 dni)
   - Zawiera produkty z konwersjami (max 300) + top klikane bez konwersji (max 100)
   - ROAS w arkuszu = ratio (8.15 = 815%), NIE procent

2. **"Historia dzienna"** — append, max 1 snapshot/dzień.
   - Od 21.02.2026: zawiera **dzienne metryki** (`DURING YESTERDAY`) — kliknięcia, koszt, konwersje, wartość za dany dzień
   - ROAS i CR **nie są** w arkuszu — liczymy je w `pricing.py` z surowych danych
   - Dane zbierają się od ~21.02.2026 — wcześniejsze wpisy mogą mieć stary format (kumulaty 45d)
   - Przydatne do: dziennych trendów per produkt, korelacji cena→wynik w czasie

3. **"Historia zmian cen"** — append, log zmian cen.
   - Porównuje cenę efektywną z POPRZEDNIEGO uruchomienia vs bieżącą
   - Typ: WZROST / SPADEK
   - Typ ceny: "promocyjna" (gdy salePrice istnieje) / "regularna"
   - Zawiera metryki z momentu wykrycia zmiany (kumulatywne)

### Jak Price Panda wykrywa zmiany
- Czyta poprzedni arkusz "Aktualne ceny" → porównuje z bieżącymi cenami z Merchant Center
- Zmiana = inna cena efektywna niż poprzednio
- Nie rozróżnia "cena obniżona o 5% bo dostawca zmienił cennik" vs "włączono promocję"
- Kolumna "Typ ceny" mówi czy OBECNIE jest cena promocyjna vs regularna

## KROK 0 — Walidacja danych PRZED analizą

**ZAWSZE wykonaj PRZED analizą cenową** — użyj `validate_price_changes()`:

```python
from bdos.integrations.pricing import read_price_changes, validate_price_changes
changes = read_price_changes(ctx.account, ctx.reg)
validation = validate_price_changes(changes)
```

### Co sprawdza `validate_price_changes()`:
0. **Filtr mikrozmian** (`min_change_pct=5.0`) — zmiany < 5% to szum walutowy/cennikowy (przeliczniki kursowe, drobne aktualizacje feedu). Odrzucane PRZED analizą. `significant_changes` = ile zostało, `filtered_out_count` = ile odrzucono.
1. **Produkty z wieloma zmianami** (`products_with_many_changes`) — >3 znaczące zmiany w 30 dni = podejrzane
2. **Flip-flop** (`flip_flop_products`) — promo→podwyżka→promo (2+ zmiany kierunku ceny)
3. **Krótkie promocje** (`short_promos`) — promo trwająca < 7 dni, potem powrót do starej ceny
4. **Ostrzeżenia** (`warnings`) — za krótka historia, brak danych, ile odrzucono jako szum

### Jak prezentować wyniki walidacji:
- "Historia zmian cen obejmuje X dni (od ... do ...)"
- "Znaleziono N zmian, produktów ze zmianami: M"
- Jeśli `validation.has_issues`:
  - Tabelka produktów z wieloma zmianami (ile zmian, w ile dni)
  - Tabelka flip-flopów (wzorzec: promo→podwyżka→promo)
  - Tabelka krótkich promocji (ile dni trwała)
- Pokaż ostrzeżenia z `validation.warnings`

### Po prezentacji — zapytaj użytkownika:
- Na jaki zakres dat patrzeć?
- Które produkty/kategorie analizować?
- Czy ignorować produkty z chaotycznymi zmianami?
- Czy skupić się na konkretnych typach zmian (promo start/end)?

**NIE przechodź do analizy bez odpowiedzi użytkownika.**

## Korelacja cena → wynik (Price Impact)

### Prawidłowe podejście — Google Ads API (PREFEROWANE)
- **NIE sumuj snapshotów dziennych** z Price Panda — to kumulaty, nie dzienne metryki
- Do analizy wpływu ceny na wyniki pobierz **dzienne dane z Google Ads API**:
  ```python
  gaql = '''SELECT segments.date, segments.product_item_id, segments.product_title,
    metrics.clicks, metrics.impressions, metrics.cost_micros,
    metrics.conversions_by_conversion_date, metrics.conversions_value_by_conversion_date
  FROM shopping_performance_view
  WHERE segments.date BETWEEN '{start}' AND '{end}'
    AND metrics.impressions > 0'''
  rows = ctx.client.query(gaql)
  ```
- Agreguj po produkt+data (mogą być duplikaty z różnych kampanii/grup)
- Porównaj sumę PRZED zmianą ceny vs sumę PO zmianie (min. 7 dni po)
- Price Panda dostarcza CENY i daty zmian, Google Ads API dostarcza DZIENNE METRYKI

### Alternatywne podejście (punkt-do-punktu z Price Panda)
- Weź snapshot "Historia dzienna" z dnia PRZED zmianą i z dnia PO zmianie (7+ dni później)
- Porównaj kumulatywne metryki — różnica pokaże kierunek, ale z szumem (45-dniowe okno się przesuwa)
- To jest przybliżenie — używaj tylko gdy Google Ads API niedostępne

### Progi wiarygodności
- **Min. koszt 10 EUR/PLN per produkt** — poniżej to szum statystyczny
- **Zmiana ceny < 5% = szum walutowy/cennikowy, ignoruj** — automatyczne feedy często przeliczają ceny po kursie walut, dając mikrozmiany 0.1–2% dziennie. To nie są decyzje cenowe.
- Min. 5 kliknięć w okresie
- Min. 7 dni po zmianie — wcześniej za mało danych
- **Typowy e-commerce z długim ogonem** (setki produktów po grosze) = analiza cenowa per produkt nie ma sensu

### Na co patrzeć
1. **ROAS przed vs po** — najważniejsza metryka wpływu ceny
2. **Conv. Rate** — czy niższa cena zwiększa konwersyjność
3. **Koszt per konwersja** — czy więcej kliknięć przy niższej cenie = tańsze konwersje
4. **Wolumen konwersji** — absolutna liczba konwersji, nie tylko procenty

### Overpriced products
- Koszt > średnia na koncie + ROAS poniżej targetu
- Produkty dużo wydające, mało zarabiające
- Rekomendacja: obniżka ceny lub wykluczenie z kampanii

## Produkty na promocji

- `is_on_promo` = cena promocyjna > 0 i niższa od regularnej
- Rabat > 15% = "promo_start" (znacząca obniżka)
- Wzrost > 15% = "promo_end" (powrót do ceny regularnej)
- Mniejsze zmiany = "price_decrease" / "price_increase"

## Czego NIE robić

1. **Nie sumuj snapshotów dziennych** — to kumulaty 45-dniowe, nie dzienne metryki!
2. **Nie porównuj różnych produktów** — tylko ten sam produkt przed/po
3. **Nie oceniaj po 1-2 dniach** — min. tydzień danych po zmianie
4. **Nie licz ręcznie** — moduł pricing.py liczy ROAS, CR, delty automatycznie
5. **Nie zakładaj przyczynowości** — korelacja cena-wynik ≠ "cena spowodowała zmianę"
6. **Nie ignoruj sezonowości** — jeśli zmiana ceny zbiegła się z Black Friday, zaznacz to
7. **Nie analizuj bez walidacji** — KROK 0 (logiczność zmian) jest obowiązkowy

## Prezentacja wyników

- **ZAWSZE tabelki** — nie opisuj danych tekstem
- **Sortuj po koszcie** — najdroższe produkty na górze (najwięcej do zyskania/stracenia)
- **ROAS procentowy** (551% nie 5.51x)
- **Conv. Rate** zamiast CR
- Zaznacz produkty na promocji
- Pokaż zmianę ceny i zmianę ROAS obok siebie (zmiana ceny -10% → ROAS +15%)

## Rekomendacje

Na podstawie analizy proponuj:
1. Które produkty wrzucić na promocję (wysoki koszt, średni ROAS, dobra konwersyjność)
2. Które promocje zakończyć (niski ROAS mimo niskiej ceny)
3. Które produkty wykluczyć z kampanii (duży koszt, zerowy lub minimalny ROAS)
4. Które ceny dostosować (produkty wrażliwe na cenę — duże zmiany ROAS przy małych zmianach ceny)
