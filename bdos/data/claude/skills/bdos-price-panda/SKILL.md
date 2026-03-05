---
description: Analiza cenowa produktów — Price Panda, zmiany cen, wpływ cen na kampanie
---

Analiza cenowa produktów (Price Panda Pro) na koncie Google Ads.

## Źródło danych — Price Panda Pro

Google Ads Script uruchamiany codziennie, zapisuje do Google Sheets.

### Instalacja skryptu na koncie

Skrypt znajduje się w `bdos/data/scripts/price_panda_pro.txt`. Aby go wgrac na konto Google Ads:

1. Otwórz Google Ads → **Narzędzia** → **Działania zbiorcze** → **Skrypty**
2. Kliknij **+** (nowy skrypt)
3. Wklej zawartość pliku `bdos/data/scripts/price_panda_pro.txt`
4. W prawym górnym rogu kliknij **Zaawansowane interfejsy API** i zaznacz **Shopping Content**
5. Uzupełnij sekcję KONFIGURACJA w skrypcie:
   - `MERCHANT_CENTER_ID` — ID Merchant Center
   - `EMAIL_RECIPIENTS` — adres email do alertów
   - `SPREADSHEET_URL` — URL arkusza Google Sheets (utwórz pusty arkusz)
   - `PRODUCT_ID_PREFIX` — prefix produktów (domyślnie `online:pl:PL:`)
6. Zapisz i **Autoryzuj** skrypt
7. Ustaw harmonogram: **codziennie**
8. Uruchom ręcznie pierwszy raz i sprawdź logi

### 3 zakładki arkusza

1. **"Aktualne ceny"** — NADPISYWANA przy każdym uruchomieniu. Ceny (regularna, promocyjna, efektywna) + metryki KUMULATYWNE za 45 dni. ROAS w arkuszu = ratio (8.15 = 815%), NIE procent.
2. **"Historia dzienna"** — append, max 1 snapshot/dzień. Od 21.02.2026: dzienne metryki (`DURING YESTERDAY`). ROAS/CR nie w arkuszu — liczymy w `pricing.py`.
3. **"Historia zmian cen"** — append, log zmian cen. Porównuje cenę efektywną z poprzedniego uruchomienia vs bieżącą. Typ: WZROST/SPADEK.

### Jak wykrywa zmiany

- Czyta poprzedni arkusz "Aktualne ceny" → porównuje z bieżącymi cenami z Merchant Center
- Nie rozróżnia "dostawca zmienił cennik" vs "włączono promocję"

### Produkty na promocji

- `is_on_promo` = cena promocyjna > 0 i niższa od regularnej
- Rabat > 15% = "promo_start", wzrost > 15% = "promo_end"

### Czego NIE robić

1. NIE sumuj snapshotów dziennych — to kumulaty!
2. NIE porównuj różnych produktów — tylko ten sam przed/po
3. NIE oceniaj po 1-2 dniach — min. tydzień
4. NIE licz ręcznie — `pricing.py` liczy automatycznie
5. NIE zakładaj przyczynowości — korelacja ≠ przyczyna
6. NIE ignoruj sezonowości
7. NIE analizuj bez walidacji — krok 2 obowiązkowy

## Konta w systemie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
# Pokaż: a.name + a.price_sheet_id (lub 'brak'). Zapytaj które konto.
```

## Procedura analizy

### Krok 1 — Połącz i sprawdź arkusz

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
print('price_sheet_id:', ctx.account.price_sheet_id or 'BRAK')
```

**Jeśli `price_sheet_id` jest zapisany** — użyj go, nie pytaj o URL.

**Jeśli `price_sheet_id` jest pusty** — zapytaj użytkownika o URL arkusza Price Panda. Z URL wyciągnij ID:
- URL: `https://docs.google.com/spreadsheets/d/ABC123/edit` → ID: `ABC123`

Zapisz od razu:
```python
acc = ctx.account
data = acc.model_dump(exclude={'alias'})
data['price_sheet_id'] = 'ABC123'  # ← wyciągnięty z URL
ctx.reg.save_account(acc.alias, data)
```

Po zakończeniu analizy **jeśli arkusz nie był wcześniej zapisany** — poinformuj:

> Zapisałem arkusz Price Panda dla tego konta. Następnym razem nie będę pytać o URL.

### Krok 2 — Walidacja danych (OBOWIĄZKOWY)

ZANIM cokolwiek analizujesz, sprawdź logiczność historii zmian cen:

```python
from bdos.integrations.pricing import read_price_changes, read_current_prices, validate_price_changes
changes = read_price_changes(ctx.account, ctx.reg)
prices = read_current_prices(ctx.account, ctx.reg)
validation = validate_price_changes(changes)
```

**Pokaż wynik walidacji:**
- Zakres dat: `validation.date_range_start` – `validation.date_range_end` (`validation.date_range_days` dni)
- Łącznie zmian: `validation.total_changes`, produktów: `validation.unique_products_changed`
- Jeśli `validation.products_with_many_changes` → tabelka: produkt, ile zmian, w ile dni
- Jeśli `validation.flip_flop_products` → tabelka: produkt, wzorzec (np. "promo→podwyżka→promo w 10 dni")
- Jeśli `validation.short_promos` → tabelka: produkt, ile dni trwała promo
- `validation.warnings` → wyświetl każdy warning

**Jeśli `validation.has_issues`** → poinformuj o problemach. Zapytaj:
- Na jaki zakres dat patrzeć?
- Które produkty/kategorie analizować?
- Czy ignorować produkty z chaotycznymi zmianami?

**Nie przechodź dalej bez odpowiedzi użytkownika.**

### Krok 3 — Raport cenowy

```python
from bdos.integrations.pricing import build_report
report = build_report(ctx.account, ctx.reg, target_roas=ctx.account.profile.target_roas)
```

Jeśli `report.low_spend_warning` jest niepusty — wyświetl ostrzeżenie PRZED tabelkami.

### Krok 4 — Analiza przed/po zmianach cen

Dla produktów ze znaczącymi zmianami cen (>= 5%) pobierz dzienne metryki z `shopping_performance_view` (→ knowledge-scripts.md).

- Agreguj po produkt+data (mogą być duplikaty z różnych kampanii)
- Porównaj sumę metryk PRZED zmianą vs PO (min. 7 dni po zmianie)
- Min. koszt 10 w walucie konta, min. 5 kliknięć
- NIE używaj "Historii dziennej" z Price Panda — to kumulaty 45-dniowe

### Krok 5 — Kandydaci do testów cenowych

Znajdź produkty z dużym ruchem/kosztem i zerowym lub niskim zwrotem — to kandydaci do obniżki cen lub wykluczenia.

Z `prices` (read_current_prices) wyfiltruj:
- **koszt > 50 w walucie konta** (sensowny wydatek)
- **konwersje == 0 LUB ROAS < 200%**
- Sortuj po koszcie malejąco

Dla każdego kandydata sprawdź:
1. **Czy jest na promocji?** Jeśli tak i nadal nie konwertuje — promo nie pomaga, rozważ wykluczenie
2. **Czy miał niedawną podwyżkę?** Jeśli tak — cena mogła zabić konwersję, zaproponuj powrót do starej ceny
3. **Ile kliknięć?** Dużo kliknięć + 0 konwersji = ludzie wchodzą ale cena odrzuca

Prezentuj jako tabelkę **"Kandydaci do testów cenowych"** z kolumnami: Produkt, Cena, Koszt, Klik, Conv, Status, Sugestia.

Kolumna **Status** — co się dzieje z ceną (np. "podwyżka +X%", "promo -X%", "bez zmian").

Kolumna **Sugestia** — zaproponuj jedno z:
- **test: obniż o X%** — produkt z potencjałem, cena za wysoka
- **test: włącz promo** — nigdy nie był na promo, warto spróbować
- **promo nie pomaga → wyklucz** — już na promo, nadal 0 konwersji
- **po podwyżce → wróć do starej ceny** — konwersja spadła po zmianie ceny

### Krok 6 — Prezentacja

Tabelki:
- **Podsumowanie** — ile produktów, ile na promo, ile z wydatkami
- **Top performers** — najlepszy ROAS (sortuj po koszcie, tylko z sensownym wydatkiem)
- **Na promocji** — rabat%, ROAS, konwersje
- **Overpriced** — duży koszt, niski ROAS (poniżej targetu)
- **Kandydaci do testów cenowych** — z kroku 5
- **Ostatnie zmiany cen** (30 dni)

### Krok 7 — Rekomendacje

- Które produkty wrzucić na promo (wysoki koszt, średni ROAS)
- Które promocje zakończyć (niski ROAS mimo niskiej ceny)
- Które wykluczyć z kampanii (duży koszt, brak konwersji)
- Które ceny dostosować (wrażliwe na cenę)
- **Które przetestować z niższą ceną** (duży ruch, zero konwersji, nie na promo)
