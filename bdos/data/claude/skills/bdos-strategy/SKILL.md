---
description: Strategia kampanii — bid strategy, skalowanie, budżety, optymalizacja
---

Strategia, bid strategy, skalowanie i budżety kampanii Google Ads.

## KROK 0 — Przeczytaj dokumentację API (OBOWIĄZKOWE)

**ZANIM napiszesz jakiekolwiek zapytanie**, przeczytaj `bdos/data/knowledge-scripts.md`. Znajdziesz tam:
- Sygnaturę `engine.execute()` i dostępne parametry
- Atrybuty obiektów (`Account`, `QueryResult`, `BdosContext`)
- Listę encji SCHEMA z obsługiwanymi polami i filtrami
- Pułapki GAQL (jakie pola działają z jakimi encjami)

**NIE ZGADUJ** nazw atrybutów, parametrów ani pól — sprawdź w dokumentacji. Każdy błąd = dodatkowe zapytanie do API + strata czasu.

Dodatkowo:
- **Przed analizą przeczytaj knowledge-domain.md** — matryca bid strategy, progi skalowania, budżety, sezonowość.
- **Przy PMax/Shopping przeczytaj knowledge-pmax-shopping.md** — kolejność startowa, feed-only, struktura, bidding, wykluczenia.

## Konta w systemie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
# Pokaż użytkownikowi nazwy kont (NIE aliasy). Zapytaj które konto i jaki aspekt strategii.
```

## Użycie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
```

## Analiza strategii konta

**PREFERUJ `engine.execute()`** zamiast surowego GAQL — engine automatycznie obsługuje pola, konwersje by conversion time, micros i cache. Surowy GAQL → pułapki (pola WHERE nie w SELECT, niekompatybilne metryki).

1. Pobierz kampanie z metrykami (cost, conversions, conv_value, IS, lost IS)
2. Sprawdź bid strategy per kampania (→ knowledge-scripts.md → Bid strategy inspekcja)
3. Porównaj z matrycą decyzyjną (→ knowledge-domain.md § 3)
4. Oceń potencjał skalowania (→ knowledge-domain.md § 5)
5. Sprawdź sezonowość (→ knowledge-domain.md § 6)
6. Przedstaw rekomendacje

## PMax — kanały (surowy GAQL)

Gdy potrzebujesz rozbić PMax na kanały (Shopping vs Search vs Display):
- Użyj `segments.ad_network_type` + `segments.ad_using_product_data`
- **`_by_conversion_date` NIE DZIAŁA z `segments.ad_using_product_data`** — używaj `metrics.conversions` i `metrics.conversions_value`
- **Pola z WHERE MUSZĄ być w SELECT** (np. `campaign.advertising_channel_type`, `campaign.status`)
- Pełny wzorzec → knowledge-scripts.md § 6 "PMax — mapowanie kanałów"

## PMax/Shopping → Search: poszukiwanie luk w pokryciu

Regularnie sprawdzaj, jakie kategorie produktów konwertują dobrze w PMax/Shopping, a nie mają dedykowanych kampanii Search. Search daje większą kontrolę nad stawkami, tekstami reklam i negatywami.

### Jak analizować

1. **Search terms z PMax** — encja `pmax_search_terms` w SCHEMA — faktyczne zapytania użytkowników z metrykami
2. **Shopping performance** — `shopping_performance_view` z segmentami `product_type_l1`, `product_type_l2` — kategorie produktów
3. **Porównaj z kampaniami Search** — mapuj zapytania i kategorie, szukaj luk
4. **Sprawdź search_terms z Search** — potwierdź, że zapytania nie są już łapane

### Sygnały do tworzenia nowej kampanii Search

- Zapytanie/kategoria generuje znaczący koszt miesięczny w PMax z ROAS powyżej progu konta
- Brak dedykowanej kampanii Search na tę kategorię
- Zapytania zakupowe mają wystarczający wolumen
- Search daje: kontrola nad copy, precyzyjne negatywy, osobne targety

### Uwagi

- Nie duplikuj słów kluczowych brandowych z PMax do Search chyba że chcesz kontrolować przekaz
- Kampanie Search na markę producenta to dobra strategia przy wysokim ROAS w PMax

## Ważne

- **Przed KAŻDĄ zmianą strategii** — sprawdź aktualne metryki i historię konta
- **Dry-run domyślnie** — pokaż co zostanie zmienione PRZED wykonaniem
- **Etykieta BDOS:DD.MM** — dodaj do każdej zmodyfikowanej kampanii
