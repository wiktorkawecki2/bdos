---
description: Strategia kampanii — bid strategy, skalowanie, budżety, optymalizacja
---

Strategia, bid strategy, skalowanie i budżety kampanii Google Ads.

## Wymagana wiedza

- **Dane**: `engine.execute()` — CLAUDE.md ściągawka API
- **Strategia**: knowledge-domain.md (bid strategy matryca, skalowanie, budżety, sezonowość)
- **PMax/Shopping**: knowledge-pmax-shopping.md (gdy dotyczy PMax/Shopping)
- **Kreacja**: knowledge-copywriting.md (gdy rekomendacja dotyczy poprawy reklam/assetów)

## Konta w systemie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
# Pokaż użytkownikowi nazwy kont (NIE aliasy). Zapytaj które konto i jaki aspekt strategii.
```

## Procedura analizy strategii

### Krok 1 — Pobierz dane i kontekst

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
account = ctx.account

# Preferencje — MUSISZ respektować w rekomendacjach strategicznych
if account.profile.preferences:
    print(f"Preferencje: {account.profile.preferences}")
# np. "nie chce broad match" → nie rekomenduj broad w strategii
# "budżet max 2000/msc na PMax" → ogranicz rekomendacje skalowania PMax
```

```python
result = ctx.engine.execute(
    entity="campaigns",
    fields=["name", "status", "type", "bid_strategy", "portfolio_strategy",
            "target_roas", "target_cpa", "budget"],
    metrics=["cost", "clicks", "conversions", "conv_value",
             "search_impression_share", "search_lost_is_budget", "search_lost_is_rank"],
    filters=["status = ENABLED", "cost > 0"],
    days=30, sort="cost desc",
)
```

### Krok 1b — Insighty sezonowe (jeśli konto ma dane sezonowości)

```python
if account.profile and account.profile.seasonality:
    from bdos.core.onboarding import get_seasonality_insights
    ly_monthly = account.profile.last_year_monthly if hasattr(account.profile, 'last_year_monthly') else {}
    insights = get_seasonality_insights(
        account.profile.seasonality,
        last_year_monthly=ly_monthly,
    )
    # Pokaż ranking, trend vs poprzedni miesiąc, lookahead — z danymi z zeszłego roku
```

Jeśli są insighty — pokaż je **przed tabelką** w sekcji **Sezonowość**. To kontekst do rekomendacji budżetowych i strategicznych:
- W szczycie → rekomenduj agresywniejsze skalowanie (budżety, cele)
- W dołku → nie obniżaj budżetów agresywnie, skup się na optymalizacji
- Przed szczytem → przygotuj kampanie teraz (learning period 7-14 dni)
- Przed dołkiem → zabezpiecz cele (tROAS/tCPA), nie skaluj

Każdy insight ma `message` (co się dzieje) i `action` (co zrobić). Uwzględniaj sezonowość we WSZYSTKICH rekomendacjach budżetowych i strategicznych w dalszej analizie.

### Krok 2 — Pokaż tabelkę z aktualną strategią

Tabelka: Kampania | Strategia | Cel | Koszt | Conv | Wartość | ROAS | IS | IS lost (budget) | IS lost (rank)

Dla kampanii z `portfolio_strategy` — pobierz cele z zasobu `bidding_strategy` (procedura w bdos-check „Bid strategy — portfolio vs zwykła").

### Krok 3 — Diagnoza per kampania

Dla każdej kampanii oceń wg knowledge-domain.md „Bid strategy":

1. **Czy strategia pasuje do celu?** (e-commerce = Max Value/tROAS, lead gen = Max Conv/tCPA, brand = tIS)
2. **Czy ma cel (target)?** Brak celu ≠ problem — sprawdź kontekst (knowledge-domain.md „Kiedy REKOMENDOWAĆ ustawienie celu")
3. **Faktyczny ROAS/CPA vs cel** — jeśli faktyczny >> cel, cel jest za niski (ogranicza)
4. **Potencjał skalowania** — IS lost by budget > 10% = przestrzeń na budżet
5. **Ryzyko** — ROAS < 200% bez celu = brak mechanizmu obronnego

### Krok 4 — Rekomendacje z mutacjami

Gdy rekomendacja wymaga zmiany, pokaż konkretny plan i czekaj na zgodę:

**Zmiana strategii biddingu:**
```python
from bdos.core.mutations import change_bidding

result = change_bidding(
    ctx,
    campaign_id=123456789,
    strategy="target_roas",    # "max_conversions", "max_value", "target_cpa", "target_roas", "target_is"
    target_roas=5.0,           # 5.0 = 500% (mnożnik, NIE procent)
    dry_run=True,              # ZAWSZE najpierw dry_run
)
```

**Zmiana budżetu (skalowanie):**
```python
from bdos.core.mutations import change_budget

result = change_budget(
    ctx,
    campaign_id=123456789,
    amount=150.0,              # nowy budżet dzienny w walucie konta
    dry_run=True,
)
```

**Zasady zmian** (→ knowledge-domain.md „Skalowanie kampanii"):
- Max +20% budżetu na tydzień
- Jeden czynnik naraz (NIE budżet + strategia jednocześnie)
- Po zmianie: monitoring 3 dni
- Po zmianie strategii: learning period 7-14 dni — nie zmieniaj targetów w tym czasie

## PMax — kanały (surowy GAQL)

Gdy potrzebujesz rozbić PMax na kanały (Shopping vs Search vs Display):
- Użyj `segments.ad_network_type` + `segments.ad_using_product_data`
- **`_by_conversion_date` NIE DZIAŁA z `segments.ad_using_product_data`** — używaj `metrics.conversions` i `metrics.conversions_value`
- **Pola z WHERE MUSZĄ być w SELECT** (np. `campaign.advertising_channel_type`, `campaign.status`)
- Pełny wzorzec → knowledge-scripts.md „Zasoby i zapytania specjalne" → PMax — mapowanie kanałów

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
