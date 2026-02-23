---
description: Use when user asks about product pricing, price changes, promotions, Price Panda, or price impact on campaign performance
---

Analiza cenowa produktów (Price Panda Pro) na koncie Google Ads.

## Źródło danych — jak działa Price Panda Pro

Price Panda Pro to Google Ads Script. Uruchamia się codziennie i zapisuje do Google Sheets.

### 3 zakładki arkusza

1. **"Aktualne ceny"** — NADPISYWANA przy każdym uruchomieniu. Ceny (regularna, promocyjna, efektywna) + metryki KUMULATYWNE za ostatnie 45 dni. ROAS w arkuszu = ratio (8.15 = 815%), NIE procent.
2. **"Historia dzienna"** — append, max 1 snapshot/dzień. Od 21.02.2026: dzienne metryki (`DURING YESTERDAY`). ROAS/CR nie w arkuszu — liczymy w `pricing.py`.
3. **"Historia zmian cen"** — append, log zmian cen. Porównuje cenę efektywną z poprzedniego uruchomienia vs bieżącą. Typ: WZROST/SPADEK.

### Jak Price Panda wykrywa zmiany
- Czyta poprzedni arkusz "Aktualne ceny" → porównuje z bieżącymi cenami z Merchant Center
- Nie rozróżnia "dostawca zmienił cennik" vs "włączono promocję"

### Walidacja — co sprawdza `validate_price_changes()`:
- **Filtr mikrozmian** (`min_change_pct=5.0`) — zmiany < 5% = szum walutowy/cennikowy, odrzucane
- **Produkty z wieloma zmianami** — >3 zmiany w 30 dni = podejrzane
- **Flip-flop** — promo→podwyżka→promo (2+ zmiany kierunku)
- **Krótkie promocje** — promo < 7 dni, potem powrót

### Korelacja cena → wynik (Price Impact)
- **NIE sumuj snapshotów dziennych** — to kumulaty, nie dzienne metryki
- Do analizy wpływu ceny: pobierz **dzienne dane z Google Ads API** (`shopping_performance_view`)
- Agreguj po produkt+data, porównaj PRZED vs PO zmianie (min. 7 dni)
- Min. koszt 10 PLN per produkt, min. 5 kliknięć, zmiana ceny < 5% = ignoruj

### Produkty na promocji
- `is_on_promo` = cena promocyjna > 0 i niższa od regularnej
- Rabat > 15% = "promo_start", wzrost > 15% = "promo_end"

### Czego NIE robić
1. Nie sumuj snapshotów dziennych — to kumulaty!
2. Nie porównuj różnych produktów — tylko ten sam przed/po
3. Nie oceniaj po 1-2 dniach — min. tydzień
4. Nie licz ręcznie — `pricing.py` liczy automatycznie
5. Nie zakładaj przyczynowości — korelacja ≠ przyczyna
6. Nie ignoruj sezonowości
7. Nie analizuj bez walidacji — KROK 0 obowiązkowy

## Konta w systemie

Uruchom skrypt żeby pobrać listę kont:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias}, price_sheet: {a.price_sheet_id or 'brak'})")
if not accs:
    print("Brak kont")
```

Zapytaj użytkownika które konto analizować (pokaż **nazwy**, NIE aliasy).

Potem wykonaj kroki:

1. **Sprawdź price_sheet_id**
   ```python
   import sys; sys.stdout.reconfigure(encoding='utf-8')
   from bdos import connect
   ctx = connect("alias-konta")
   ```
   Jeśli `ctx.account.price_sheet_id` jest pusty → zapytaj o ID arkusza Google Sheets od Price Panda Pro (to ciąg znaków z URL-a arkusza).

2. **KROK 0 — Walidacja danych (OBOWIĄZKOWY)**
   ZANIM cokolwiek analizujesz, sprawdź logiczność historii zmian cen:
   ```python
   from bdos.integrations.pricing import read_price_changes, read_current_prices, validate_price_changes
   changes = read_price_changes(ctx.account, ctx.reg)
   prices = read_current_prices(ctx.account, ctx.reg)
   validation = validate_price_changes(changes)
   ```

   **Pokaż użytkownikowi wynik walidacji:**
   - Zakres dat: `validation.date_range_start` – `validation.date_range_end` (`validation.date_range_days` dni)
   - Łącznie zmian: `validation.total_changes`, produktów ze zmianami: `validation.unique_products_changed`
   - Jeśli `validation.products_with_many_changes` → tabelka: produkt, ile zmian, w ile dni
   - Jeśli `validation.flip_flop_products` → tabelka: produkt, wzorzec (np. "promo→podwyżka→promo w 10 dni")
   - Jeśli `validation.short_promos` → tabelka: produkt, ile dni trwała promo
   - `validation.warnings` → wyświetl każdy warning
   - Rozkład wydatków: ile produktów z kosztem >= 10

   **Jeśli `validation.has_issues`** → poinformuj użytkownika, że historia zmian ma problemy.

   **Zapytaj użytkownika:**
   - Na jaki zakres dat patrzeć?
   - Które produkty/kategorie analizować (albo wszystkie)?
   - Czy ignorować produkty z chaotycznymi zmianami?

   **Nie przechodź dalej bez odpowiedzi użytkownika.**

4. **Pobierz i przeanalizuj dane**
   ```python
   from bdos.integrations.pricing import build_report
   report = build_report(ctx.account, ctx.reg, target_roas=ctx.account.profile.target_roas)
   ```

4b. **Analiza przed/po zmianach cen — ZAWSZE z Google Ads API**
   Dla produktów ze znaczącymi zmianami cen (>= 5%) pobierz dzienne metryki z Google Ads API:
   ```python
   gaql = '''SELECT segments.date, segments.product_item_id, segments.product_title,
     metrics.clicks, metrics.impressions, metrics.cost_micros,
     metrics.conversions_by_conversion_date, metrics.conversions_value_by_conversion_date
   FROM shopping_performance_view
   WHERE segments.date BETWEEN '{start}' AND '{end}'
     AND metrics.impressions > 0'''
   rows = ctx.client.query(gaql)
   ```
   - Agreguj po produkt+data (mogą być duplikaty z różnych kampanii)
   - Porównaj sumę metryk PRZED zmianą ceny vs PO (min. 7 dni po zmianie)
   - NIE używaj "Historii dziennej" z Price Panda — to kumulaty 45-dniowe

5. **Sprawdź ostrzeżenie o niskich wydatkach**
   Jeśli `report.low_spend_warning` jest niepusty — wyświetl ostrzeżenie PRZED tabelkami.

6. **Prezentacja w tabelkach**:
   - Podsumowanie: ile produktów, ile na promo, ile z wydatkami
   - Top performers — najlepszy ROAS (sortuj po koszcie, tylko produkty z sensownym wydatkiem)
   - Produkty na promocji — rabat%, ROAS, konwersje
   - Overpriced — duży koszt, niski ROAS (poniżej targetu)
   - Ostatnie zmiany cen (30 dni)

7. **Rekomendacje**
   - Które produkty wrzucić na promo (wysoki koszt, średni ROAS)
   - Które promocje zakończyć (niski ROAS mimo niskiej ceny)
   - Które wykluczyć z kampanii (duży koszt, brak konwersji)
   - Które ceny dostosować (wrażliwe na cenę)

