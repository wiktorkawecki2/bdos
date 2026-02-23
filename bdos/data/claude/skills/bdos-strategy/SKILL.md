---
description: Use when user asks about bid strategies, scaling campaigns, budget optimization, seasonality, or strategic decisions for Google Ads campaigns
---

Strategia, bid strategy, skalowanie i budżety kampanii Google Ads.

## Konta w systemie

Uruchom skrypt żeby pobrać listę kont:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias})")
if not accs:
    print("Brak kont w systemie")
```

Zapytaj użytkownika które konto i jaki aspekt strategii (pokaż **nazwy** kont, NIE aliasy).

## Użycie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
```

## PMax/Shopping → Search: poszukiwanie luk w pokryciu

Dobra praktyka: regularnie sprawdzać, jakie kategorie produktów konwertują dobrze w PMax i Shopping, a nie mają jeszcze dedykowanych kampanii Search. Search daje większą kontrolę nad stawkami, tekstami reklam i negatywami.

### Jak analizować (krok po kroku)

1. **Pobierz search terms z PMax** przez `campaign_search_term_view` — pokaże faktyczne zapytania użytkowników z kampanii PMax z pełnymi metrykami
2. **Pobierz shopping_performance_view** z segmentami `product_type_l1`, `product_type_l2` — pokaże kategorie produktów z metrykami
3. **Porównaj z istniejącymi kampaniami Search** — mapuj zapytania i kategorie na kampanie Search, szukaj luk
4. **Sprawdź search_terms z kampanii Search** (`search_term_view`) — potwierdź, że zapytania z danej kategorii nie są już łapane

### Sygnały do tworzenia nowej kampanii Search

- Zapytanie/kategoria generuje >500 PLN/msc w PMax z ROAS > próg konta
- Brak dedykowanej kampanii Search na tę kategorię
- Zapytania zakupowe z tej kategorii mają wystarczający wolumen
- Search daje dodatkowe korzyści: kontrola nad copy reklamowym, precyzyjne negatywy, osobne CPA/ROAS targety

### Uwagi

- **`campaign_search_term_view`** — pełne search terms z PMax, łącznie z metrykami. Kluczowy zasób do tej analizy.
- Nie duplikuj słów kluczowych brandowych z PMax do Search chyba że chcesz kontrolować przekaz
- Kampanie Search na markę producenta (np. Sloggi, Triumph) to dobra strategia przy wysokim ROAS w PMax
- Encja `pmax_search_terms` w SCHEMA — gotowa do użycia przez `qe.execute()`

### Przykładowe zapytania GAQL

**Search terms z PMax:**
```sql
SELECT
  campaign_search_term_view.search_term,
  campaign.name,
  metrics.impressions, metrics.clicks,
  metrics.cost_micros, metrics.conversions,
  metrics.conversions_value
FROM campaign_search_term_view
WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  AND segments.date DURING LAST_30_DAYS
  AND metrics.impressions > 0
ORDER BY metrics.conversions_value DESC
```

**Kategorie produktowe (Shopping + PMax z feedem):**
```sql
SELECT
  campaign.name,
  segments.product_type_l1,
  segments.product_type_l2,
  metrics.impressions, metrics.clicks,
  metrics.cost_micros, metrics.conversions,
  metrics.conversions_value
FROM shopping_performance_view
WHERE segments.date DURING LAST_30_DAYS
  AND metrics.cost_micros > 0
ORDER BY metrics.conversions_value DESC
```

## Bid Strategies — matryca decyzyjna

### Kiedy która strategia

| Strategia | Cel | Wymagania | Kiedy stosować |
|---|---|---|---|
| **Manual CPC** | Pełna kontrola stawek | Czas na optymalizację | Nowe kampanie z małym budżetem, testowanie |
| **Enhanced CPC** | CPC z lekkim Smart Bidding | Min. 15 konwersji/msc | Przejście z Manual CPC, niski budżet |
| **Maximize Clicks** | Maksymalizacja ruchu | Budżet dzienny ustawiony | Brand kampanie, budowanie ruchu |
| **Target CPA** | Kontrola kosztu konwersji | Min. 30 konwersji/msc (15 to minimum) | Lead gen, stabilne konwersje |
| **Target ROAS** | Kontrola zwrotu z reklam | Min. 50 konwersji/msc + tracking wartości | E-commerce z historią konwersji |
| **Maximize Conversions** | Maksymalizacja konwersji w budżecie | Budżet dzienny ustawiony ściśle | Gdy brakuje danych na Target CPA |
| **Maximize Conv. Value** | Maksymalizacja wartości w budżecie | Tracking wartości konwersji | Gdy brakuje danych na Target ROAS |

### Ścieżka migracji strategii
1. **Nowe konto / kampania**: Manual CPC → Enhanced CPC (po 15+ konwersji)
2. **Lead gen stabilny**: Enhanced CPC → Target CPA (po 30+ konwersji/msc)
3. **E-commerce stabilny**: Enhanced CPC → Target ROAS (po 50+ konwersji/msc)
4. **Za mało konwersji na target**: Maximize Conversions / Maximize Conv. Value z ścisłym budżetem

### Pułapki
- Target CPA/ROAS z za agresywnym targetem → kampania przestaje wydawać
- Maximize Conversions bez ścisłego budżetu → niekontrolowane wydatki
- Zmiana strategii = learning period (7–14 dni) — nie zmieniaj targetów w tym czasie

## Budżety

### Kalkulacja dziennego budżetu
- Google może wydać do 2x dziennego budżetu w danym dniu (ale miesięczny limit = 30.4 × dzienny)
- Budżet startowy nowej kampanii = 30% średnich dziennych wydatków per kampania na koncie
- Formuła: `daily_budget = daily_avg_cost / campaigns_count * 0.3`

### Shared vs. Dedicated budżety
- **Dedicated (domyślne)**: osobny budżet per kampania — pełna kontrola
- **Shared**: wspólny budżet dla grupy kampanii — Google sam alokuje
- Shared ma sens gdy: kampanie mają ten sam cel i podobny ROAS/CPA
- UWAGA: API domyślnie tworzy shared budżet! Zawsze `explicitly_shared = False`

### Pacing
- "Standard" (domyślne) — równomierny rozkład w ciągu dnia
- "Accelerated" (niedostępne dla Search) — wydaje jak najszybciej
- Jeśli budżet wyczerpuje się do 14:00 → kampania traci wieczorny ruch → podnieś budżet lub zawęź targeting

## Skalowanie kampanii

### Zasady bezpiecznego skalowania
- **Max +20% budżetu na tydzień** — większe skoki destabilizują Smart Bidding
- Po każdej zmianie: monitoring 3 dni zanim ocenisz wyniki
- Nie zmieniaj budżetu i strategii jednocześnie — jeden czynnik naraz

### Progi skalowania
| Sygnał | Akcja |
|---|---|
| ROAS > cel + 30%, IS limited by budget > 10% | Podnieś budżet +15–20% |
| CPA < cel, Conv.Rate stabilny, IS limited > 20% | Podnieś budżet +10–15% |
| ROAS/CPA w celu, IS limited < 5% | Budżet ok — szukaj nowych keywords |
| ROAS/CPA pogarsza się po podwyżce | Cofnij do poprzedniego budżetu, poczekaj tydzień |

### Skalowanie przez ekspansję
1. Nowe grupy reklam z pokrewnymi frazami
2. Nowe kampanie na nowe segmenty produktów
3. Rozszerzenie lokalizacji (ale monitoruj CPA per region)
4. Dodanie broad match do fraz z dobrym exact match performance

## Sezonowość

### Przygotowanie na szczyt sezonu
1. **4–6 tygodni przed**: zwiększ budżet o 10–15% co tydzień — daj Smart Bidding czas na adaptację
2. **2 tygodnie przed**: przygotuj nowe kreacje (RSA, assety) związane z sezonem
3. **W szczycie**: nie zmieniaj strategii — pozwól algorytmom pracować. Podnoś budżet jeśli IS limited
4. **Po szczycie**: stopniowo obniżaj budżet (10–15%/tydzień), nie ucinaj nagle

### Typowe sezony (e-commerce PL)
- Styczeń: wyprzedaże zimowe
- Marzec-Kwiecień: wiosna, Wielkanoc
- Maj-Czerwiec: Dzień Matki, Dzień Ojca, Dzień Dziecka
- Sierpień-Wrzesień: back to school
- Listopad: Black Friday / Cyber Monday (największy peak)
- Grudzień: święta Bożego Narodzenia

### Seasonality adjustments (Google Ads)
- Użyj "Seasonality adjustments" w Google Ads dla krótkich (1–7 dni) eventów
- Dla dłuższych trendów — pozwól Smart Bidding dostosować się naturalnie
- NIE ustawiaj seasonality adjustment na > 14 dni — to zaburza uczenie się algorytmu

## Ważne

- **Przed KAŻDĄ zmianą strategii** — sprawdź aktualne metryki i historię konta
- **Dry-run domyślnie** — pokaż co zostanie zmienione PRZED wykonaniem
- **Etykieta BDOS:DD.MM** — dodaj do każdej zmodyfikowanej kampanii
