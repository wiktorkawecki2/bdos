---
description: Use when user asks about account health, performance, diagnostics, or wants to check how a Google Ads account is doing
---

Diagnostyka konta Google Ads — sprawdź co się dzieje, znajdź problemy, daj rekomendacje.

<!-- INJECT: knowledge-diagnostics.md#Zasady analizy -->

<!-- INJECT: knowledge-diagnostics.md#Gdzie szukać lokalizacji -->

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

<!-- INJECT: knowledge-scripts.md#Obiekty zwracane -->

<!-- INJECT: knowledge-scripts.md#QueryEngine -->

<!-- INJECT: knowledge-scripts.md#Pułapki -->
