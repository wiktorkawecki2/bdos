---
description: Use when user asks about account health, performance, diagnostics, or wants to check how a Google Ads account is doing
---

Diagnostyka konta Google Ads — sprawdź co się dzieje, znajdź problemy, daj rekomendacje.

Przed analizą przeczytaj `bdos/data/knowledge-diagnostics.md` — zawiera szczegóły API (enumy, lokalizacje per typ kampanii, zasady filtrowania).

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

Zapytaj użytkownika które konto zdiagnozować. Pokaż **tabelkę** z kolumnami: Konto | Reguły (ustalone / brak). NIE pokazuj aliasów.

Potem wykonaj kroki:

1. **Załaduj konto**
   ```python
   import sys; sys.stdout.reconfigure(encoding='utf-8')
   from bdos import connect
   ctx = connect("alias-konta")
   account = ctx.account
   ```

2. **Sprawdź czy konto ma reguły**
   Jeśli `account.configured == False` lub `len(account.rules) == 0` → zaproponuj ustalenie reguł i kontekstu biznesowego (skill `/bdos-setup`). Jeśli użytkownik odmówi — kontynuuj bez reguł.

3. **Przeczytaj kontekst Account Learnera**
   ```python
   print(ctx.account_learner.get_account_context(ctx.account.id))
   ```
   Uwzględnij insighty i sugestie w analizie.

4. **Uruchom diagnostykę**
   ```python
   from bdos.engine.rule_engine import RuleEngine
   rule_engine = RuleEngine(engine=ctx.engine, store=ctx.store)
   report = rule_engine.run(ctx.account, days=30)
   ```

5. **Pokaż wyniki**
   - **Nad każdą tabelką** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*
   - Posortowane: HIGH → MEDIUM → LOW
   - Każdy finding z severity, opisem i danymi
   - Rekomendacje co zrobić

6. **Zapisz akcję**
   ```python
   ctx.account_learner.record(ctx.account.id, "diagnose",
       detail={"findings": len(report.findings),
               "high": len(report.high),
               "days": 30})
   ```

## Krytyczne API — NIE zgaduj, używaj DOKŁADNIE tych nazw

**DiagnosticReport** (z `rule_engine.run()`):
- `report.findings` → list[Finding] — WSZYSTKIE findingsy
- `report.high` / `report.medium` / `report.low` → filtrowane po severity (properties)
- `report.period` → str — NIE `.days`!
- `report.summary` → dict: `total_issues`, `high_count`, `medium_count`, `low_count`

**Finding** (element raportu):
- `f.rule_name`, `f.severity` ("high"/"medium"/"low"), `f.entity_type`, `f.entity_name`
- `f.message` → tekst alertu
- `f.raw_data` → dict z danymi — NIE `.data`!

**QueryResult** (z `engine.execute()`):
- `result.data` → list[dict] — TO iterujesz, NIE sam result!
- `result.row_count`, `result.gaql`, `result.from_cache`

**Encje SCHEMA** (do `engine.execute(entity=...)`):
- `campaigns`: name, status, type, bid_strategy, budget, target_cpa, target_roas
- `adgroups`: name, status, campaign, type
- `keywords`: keyword, match_type, quality_score, status, campaign, adgroup
- `search_terms`: term, campaign, adgroup, status
- `ads`: ad_id, ad_type, status, strength, campaign, adgroup
- Metryki: impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa

## Ad-hoc zapytania (poza diagnostyką)

Gdy potrzebujesz dodatkowych danych (np. search terms, geo, quality score):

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

`engine.execute()` automatycznie: konwertuje micros, dodaje `segments.date`, używa konwersji by conversion time.

## Ważne

- **ZAWSZE filtruj po status = ENABLED** — wyłączone/wstrzymane kampanie nie mają sensu
- **Pobieraj TYLKO dane z wydatkami > 0** w danym okresie
- **Sortuj od największych wydatków** — najważniejsze elementy na górze
- **Prezentuj w tabelkach** z wartością konwersji (conv_value) — to kluczowa metryka
- Nad tabelką informuj że dane używają konwersji wg czasu konwersji (by conversion time)
- **ROAS** — format procentowy (551% nie 5.51x). Pisz "Conv.Rate" nie "CR"
- **GAQL nie obsługuje OR ani !=** — osobne zapytania / NOT IN
- **Pole w WHERE musi być w SELECT** — inaczej GaqlValidator rzuci błąd
- **NIE pokazuj aliasów kont** — pokazuj nazwę konta
