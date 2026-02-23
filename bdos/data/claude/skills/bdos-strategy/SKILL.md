---
description: Use when user asks about bid strategies, scaling campaigns, budget optimization, seasonality, or strategic decisions for Google Ads campaigns
---

Strategia, bid strategy, skalowanie i budżety kampanii Google Ads.

**Przed analizą przeczytaj knowledge-domain.md** — tam matryca bid strategy, progi skalowania, budżety, sezonowość.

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

## Analiza strategii konta

1. Pobierz kampanie z metrykami (cost, conversions, conv_value, IS, lost IS)
2. Sprawdź bid strategy per kampania (query → knowledge-scripts.md → Bid strategy inspekcja)
3. Porównaj z matrycą decyzyjną (→ knowledge-domain.md § 3)
4. Oceń potencjał skalowania (→ knowledge-domain.md § 5)
5. Sprawdź sezonowość (→ knowledge-domain.md § 6)
6. Przedstaw rekomendacje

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

## Ważne

- **Przed KAŻDĄ zmianą strategii** — sprawdź aktualne metryki i historię konta
- **Dry-run domyślnie** — pokaż co zostanie zmienione PRZED wykonaniem
- **Etykieta BDOS:DD.MM** — dodaj do każdej zmodyfikowanej kampanii
