# Wiedza ekspercka — Strategia i optymalizacja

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

## Obszary do uzupełnienia

- **Bid strategies — matryca** — kiedy Manual CPC, Enhanced CPC, Target CPA, Target ROAS, Maximize Conversions — per etap konta i cele
- **Budżety** — kalkulacja dziennego budżetu, shared budgets, pacing, sezonowość
- **Struktura konta** — SKAG vs STAG vs tematyczne, kiedy konsolidować kampanie
- **Skalowanie** — jak bezpiecznie zwiększać budżet, progi procentowe, monitoring po zmianie
- **Account sizing** — ile kampanii/grup/słów kluczowych ma sens per wielkość biznesu
