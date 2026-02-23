---
description: Diagnostyka konta Google Ads — kondycja, wyniki, problemy, rekomendacje
---

Diagnostyka konta Google Ads — sprawdź co się dzieje, znajdź problemy, daj rekomendacje.

## KROK 0 — Przeczytaj dokumentację API (OBOWIĄZKOWE)

**ZANIM napiszesz jakiekolwiek zapytanie**, przeczytaj `bdos/data/knowledge-scripts.md`. Znajdziesz tam:
- Sygnaturę `engine.execute()` i dostępne parametry
- Atrybuty obiektów (`Account`, `QueryResult`, `BdosContext`)
- Listę encji SCHEMA z obsługiwanymi polami i filtrami
- Pułapki GAQL (jakie pola działają z jakimi encjami)

**NIE ZGADUJ** nazw atrybutów, parametrów ani pól — sprawdź w dokumentacji. Każdy błąd = dodatkowe zapytanie do API + strata czasu.

Dodatkowo:
- **Przed diagnostyką przeczytaj knowledge-domain.md** — zasady analizy, rozpoznawanie brandowych, diagnostyka bid strategy.
- **Przy PMax/Shopping przeczytaj knowledge-pmax-shopping.md** — red flagi, analiza placementów, feed, kanibalizacja.

## Co sprawdzać przy diagnostyce

Poza automatycznymi regułami, sprawdź:
- **Kampanie brandowe** — rozpoznaj i oceń osobno (→ knowledge-domain.md § 2)
- **Bid strategy** — czy strategia odpowiada celowi kampanii (→ knowledge-domain.md § 3)
- **Geo targeting** — PRESENCE vs PRESENCE_OR_INTEREST (→ knowledge-domain.md § 1)
- **Skalowanie** — czy budżet ogranicza wyniki, IS limited (→ knowledge-domain.md § 5)

## Konta w systemie

Uruchom skrypt żeby pobrać listę kont:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias}, reguły: {'ustalone' if a.configured else 'brak'})")
if not accs:
    print("Brak kont w systemie")
```

Zapytaj użytkownika które konto zdiagnozować (pokaż **nazwy** kont, NIE aliasy).

## Procedura diagnostyki

1. **Załaduj konto**
   ```python
   import sys; sys.stdout.reconfigure(encoding='utf-8')
   from bdos import connect
   ctx = connect("alias-konta")
   account = ctx.account
   ```

2. **Sprawdź czy konto ma reguły**
   Jeśli `account.configured == False` lub `len(account.rules) == 0` → zaproponuj ustalenie reguł i kontekstu biznesowego (skill `/bdos-setup`). Jeśli użytkownik odmówi — kontynuuj bez reguł.

3. **Uruchom diagnostykę**
   ```python
   from bdos.engine.rule_engine import RuleEngine
   rule_engine = RuleEngine(engine=ctx.engine)
   report = rule_engine.run(ctx.account, days=30)
   ```

4. **Pokaż wyniki**
   - Posortowane: HIGH → MEDIUM → LOW
   - Każdy finding z severity, opisem i danymi
   - Rekomendacje co zrobić

## Ad-hoc zapytania (poza diagnostyką)

Gdy potrzebujesz dodatkowych danych:

```python
result = ctx.engine.execute(
    entity="search_terms",
    metrics=["cost", "clicks", "conversions", "conv_value"],
    filters=["cost > 0", "status = ENABLED"],
    days=30, sort="cost desc", limit=50,
)
for row in result.data:  # ← .data, NIE sam result!
    print(row["term"], row["cost"], row["clicks"])
```
