---
description: Diagnostyka konta Google Ads — kondycja, wyniki, problemy, rekomendacje
---

Diagnostyka konta Google Ads — sprawdź co się dzieje, znajdź problemy, daj rekomendacje.

## Wymagana wiedza

- **Dane**: `engine.execute()` — sygnatury i encje SCHEMA w CLAUDE.md ściągawka API
- **Zasady analizy**: knowledge-domain.md (brand, bid strategy, skalowanie, prezentacja)
- **PMax/Shopping**: knowledge-pmax-shopping.md (gdy konto ma PMax/Shopping)
- **Ocena reklam**: knowledge-copywriting.md § 10 „Ocena i poprawa istniejących reklam" (niski CTR, niski QS, dużo kliknięć bez konwersji)

## Co sprawdzać przy diagnostyce

Poza automatycznymi regułami, sprawdź:
- **Kampanie brandowe** — rozpoznaj i oceń osobno (→ knowledge-domain.md „Rozpoznawanie kampanii brandowych")
- **Bid strategy** — czy strategia odpowiada celowi kampanii (→ knowledge-domain.md „Bid strategy"). **UWAGA:** kampania może używać strategii zwykłej (campaign-level) lub portfolio (shared). Mają różne metody pobierania danych — patrz sekcja „Bid strategy — portfolio vs zwykła" poniżej
- **Geo targeting** — PRESENCE vs PRESENCE_OR_INTEREST (→ knowledge-domain.md „Zasady analizy kampanii")
- **Skalowanie** — czy budżet ogranicza wyniki, IS limited (→ knowledge-domain.md „Skalowanie kampanii")
- **Reklamy** — ocena jakości RSA/PMax assetów (→ knowledge-copywriting.md § 10: niski CTR, niski QS, dużo kliknięć bez konwersji)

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

2. **Sprawdź kontekst konta** (reguły, preferencje, cele)
   ```python
   print(ctx.context)
   # Sprawdź preferencje — musisz je respektować w rekomendacjach
   if account.profile.preferences:
       print(f"Preferencje: {account.profile.preferences}")
   # Sprawdź target — do odniesienia wyników
   if account.profile.target_cpa:
       print(f"Target CPA: {account.profile.target_cpa}")
   if account.profile.target_roas:
       print(f"Target ROAS: {account.profile.target_roas}")
   ```
   Jeśli `account.configured == False` lub `len(account.rules) == 0` → zaproponuj ustalenie reguł i kontekstu biznesowego (skill `/bdos-setup`). Jeśli użytkownik odmówi — kontynuuj bez reguł.

   **Preferencje uwzględniaj w rekomendacjach** — np. jeśli klient "nie chce broad match", nie rekomenduj przejścia na broad. Jeśli ma limit budżetu na PMax, nie proponuj zwiększenia ponad limit.

3. **Uruchom diagnostykę**
   ```python
   from bdos.engine.rule_engine import RuleEngine
   rule_engine = RuleEngine(engine=ctx.engine)
   report = rule_engine.run(ctx.account, days=30)
   ```

4. **Insighty sezonowe** (jeśli konto ma dane sezonowości)
   ```python
   if account.profile and account.profile.seasonality:
       from bdos.core.onboarding import get_seasonality_insights
       from datetime import date

       # Dane rok do roku — wartość konwersji z bieżącego i zeszłorocznego miesiąca
       current_month = date.today().month
       current_day = date.today().day
       yoy_data = None
       try:
           # Bieżący miesiąc (do dziś)
           curr = ctx.engine.execute(entity="campaigns", fields=["conv_value"],
                                     filters=["cost > 0"], days=current_day)
           # Ten sam okres rok temu
           last_year_start = date(date.today().year - 1, current_month, 1)
           last_year_end = date(date.today().year - 1, current_month, current_day)
           ly = ctx.engine.execute(entity="campaigns", fields=["conv_value"],
                                   filters=["cost > 0"],
                                   days=(date.today() - last_year_start).days,
                                   segment_by="date")
           # Filtruj tylko dni z zeszłorocznego tego samego miesiąca
           ly_value = sum(r["conv_value"] for r in ly.data
                         if r.get("date","")[:7] == last_year_start.strftime("%Y-%m"))
           curr_value = sum(r["conv_value"] for r in curr.data)
           if ly_value > 0:
               yoy_data = {"current_value": curr_value, "previous_value": ly_value}
       except Exception:
           pass

       # last_year_monthly — dane z poprzedniego roku do konkretnych porównań
       ly_monthly = account.profile.last_year_monthly if hasattr(account.profile, 'last_year_monthly') else {}

       insights = get_seasonality_insights(
           account.profile.seasonality,
           yoy_data=yoy_data,
           last_year_monthly=ly_monthly,
       )
   ```
   Pokaż insighty na początku raportu w sekcji **Sezonowość** (4 perspektywy):
   - **Ranking** — który to był miesiąc w zeszłym roku (z konkretnymi kwotami)
   - **Vs poprzedni miesiąc** — jak wyglądała zmiana w zeszłym roku (z kwotami)
   - **Lookahead** — co było dalej w zeszłym roku (z kwotami)
   - **Rok do roku** — bieżący miesiąc vs ten sam rok temu
   Każdy insight ma `message` i `action`. Puste `action` = nie pokazuj.

5. **Pokaż wyniki diagnostyki**
   - Posortowane: HIGH → MEDIUM → LOW
   - Każdy finding z severity, opisem i danymi
   - Rekomendacje co zrobić
   - **Uwzględnij sezonowość w komentarzach** — jeśli spadek wyników pokrywa się z dołkiem sezonowym, zaznacz że to normalne

## Bid strategy — portfolio vs zwykła

Kampania może używać strategii **zwykłej** (ustawionej na kampanii) lub **portfolio** (współdzielonej między kampaniami). Cel (target ROAS/CPA) pobiera się inaczej:

- **Zwykła** — cel jest w polach kampanii: `campaign.maximize_conversion_value.target_roas`, `campaign.maximize_conversions.target_cpa_micros`
- **Portfolio** — pola kampanii zwracają 0. Cel jest w zasobie `bidding_strategy`

**Jak rozpoznać?** Pole `portfolio_strategy` w SCHEMA campaigns — jeśli niepuste, kampania używa portfolio.

**Procedura:**

1. Pobierz kampanie z polem `portfolio_strategy`:
   ```python
   result = ctx.engine.execute(
       entity="campaigns",
       fields=["name", "status", "bid_strategy", "portfolio_strategy", "target_roas", "target_cpa"],
       filters=["status = ENABLED"],
   )
   ```

2. Dla kampanii z niepustym `portfolio_strategy` — pobierz cele z zasobu `bidding_strategy`:
   ```python
   rows = ctx.client.query("""SELECT
     bidding_strategy.resource_name,
     bidding_strategy.name,
     bidding_strategy.type,
     bidding_strategy.target_roas.target_roas,
     bidding_strategy.target_cpa.target_cpa_micros,
     bidding_strategy.maximize_conversion_value.target_roas,
     bidding_strategy.maximize_conversions.target_cpa_micros,
     bidding_strategy.status,
     bidding_strategy.campaign_count
   FROM bidding_strategy""")
   ```
   Klucze zwrotne: `bidding_strategy_name`, `bidding_strategy_type`, `target_roas`, `target_cpa_micros` (itp.).

3. Dopasuj po `resource_name` — portfolio_strategy kampanii = resource_name strategii.

**PUŁAPKA — pole z celem zależy od TYPU strategii:**

| Typ strategii (type) | Pole z celem ROAS | Pole z celem CPA |
|---|---|---|
| 8 = TARGET_ROAS | `bidding_strategy.target_roas.target_roas` | — |
| 9 = TARGET_CPA | — | `bidding_strategy.target_cpa.target_cpa_micros` |
| 6 = MAXIMIZE_CONVERSION_VALUE | `bidding_strategy.maximize_conversion_value.target_roas` | — |
| 7 = MAXIMIZE_CONVERSIONS | — | `bidding_strategy.maximize_conversions.target_cpa_micros` |

- **`maximize_conversion_value.target_roas` zwraca 0 dla portfolio typu TARGET_ROAS!** Sprawdzaj właściwe pole wg typu.
- Wartość `target_roas` to mnożnik: 20.0 = 2000%, 5.0 = 500%.
- Jeśli nie sprawdzisz właściwego pola, błędnie zdiagnozujesz kampanię jako „bez celu" gdy cel jest ustawiony na portfolio.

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
