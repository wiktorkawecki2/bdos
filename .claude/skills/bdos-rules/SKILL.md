---
description: Use when user asks about diagnostic rules, alert thresholds, or wants to add/edit/remove rules for a Google Ads account
---

Pokaż i edytuj reguły diagnostyczne konta Google Ads.

Przed analizą przeczytaj `bdos/data/knowledge-diagnostics.md` — zawiera instrukcje analizy (enumy, gdzie szukać lokalizacji per typ kampanii, zasady filtrowania).

## Konta w systemie
!`python -c "import sys; sys.stdout.reconfigure(encoding='utf-8'); from bdos.core.registry import Registry; accs=Registry().all(); [print(f'- {a.name} (alias: {a.alias}, reguł: {len(a.rules)})') for a in accs] if accs else print('Brak kont')"`

Zapytaj użytkownika o które konto chodzi. Pokaż **tabelkę** z kolumnami: Konto | Reguły (✅ ustalone / ❌ brak). NIE pokazuj aliasów.

Potem:
1. Wczytaj konto z ~/.bdos/accounts.yaml (klucz = alias)
2. Pokaż aktualne reguły w czytelnej formie:

   🔴 HIGH: CPA za wysokie — campaigns — cpa > 150
   🔴 HIGH: Marnowanie na frazy — search_terms — cost > 80 AND conversions = 0
   🟡 MEDIUM: Ograniczenie budżetowe — campaigns — search_lost_is_budget > 15
   🟢 LOW: Słaby CTR — campaigns — ctr < 0.02 AND impressions > 1000

3. Zapytaj co chcę zrobić:
   - Dodać nową regułę
   - Usunąć regułę
   - Zmienić próg w istniejącej regule
   - Skopiować reguły z innego konta
   - Zresetować do proponowanych (przelicz z danych konta)

4. Po zmianach — zapisz zaktualizowany plik YAML

Reguły mają format:
```yaml
- name: "Czytelna nazwa"
  entity: campaigns | keywords | search_terms | ads | adgroups
  condition: "wyrażenie logiczne"
  severity: high | medium | low
  message: "Template z {placeholderami}"
  compare: previous_period  # opcjonalnie
```
