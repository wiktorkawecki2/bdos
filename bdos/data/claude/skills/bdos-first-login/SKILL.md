---
description: Use when a Google Ads account needs first-time configuration, onboarding, goal setting, or KPI targets
---

Skonfiguruj konto Google Ads przy pierwszym użyciu (first login).

Procedura uruchamiana gdy `account.configured == False`. Przeprowadza pełną konfigurację: raport otwarcia, cel, targety, reguły, safety.

## Nieskonfigurowane konta
!`python -c "import sys; sys.stdout.reconfigure(encoding='utf-8'); from bdos.core.registry import Registry; accs=[a for a in Registry().all() if not a.configured]; print(f'Konta bez reguł i kontekstu biznesowego: {len(accs)}'); [print(f'- {a.name} (alias: {a.alias})') for a in accs] if accs else print('Wszystkie konta mają ustalone reguły')"`

Zapytaj użytkownika które konto skonfigurować (pokaż **nazwy**, NIE aliasy).

## Krok 1 — Raport otwarcia

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.onboarding import fetch_opening_report
from bdos.core.registry import Registry

registry = Registry()
creds = registry.credentials
account = registry.get(alias)  # alias podany przez użytkownika lub kontekst

report = fetch_opening_report(account.id, creds, account.mcc_id)
```

**Nad każdą tabelką** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*

Pokaż raport w tabelkach:
- **Struktura konta** — tabela per typ kampanii (aktywne, wstrzymane, wydatki, konwersje, wartość)
- **Top 5 kampanii** po wydatkach (nazwa, typ, koszt, konwersje, CPA, ROAS%)
- **Mediany** — mediana CPA, ROAS, CPC, kosztu kampanii
- **Oczywiste problemy** — lista (jeśli są)

## Krok 2 — Cel biznesowy

Zapytaj: **Jaki jest główny cel tego konta?**
- **E-commerce** — sprzedaż online, ROAS jest kluczowy
- **Lead generation** — pozyskiwanie leadów/zapytań, CPA jest kluczowy
- **Brand** — budowanie rozpoznawalności, Impression Share jest kluczowy

## Krok 3 — Targetowe KPI

Zależnie od celu zapytaj o target:
- **E-commerce**: "Jaki ROAS% jest Twoim celem? (np. 500%)" — zaproponuj medianę z raportu jeśli użytkownik nie wie. Opcjonalnie: targetowy CPA.
- **Lead gen**: "Jaki CPA jest Twoim celem? (np. 80 PLN)" — zaproponuj medianę z raportu.
- **Brand**: "Jaki maksymalny CPA akceptujesz jako safety net?" — zaproponuj 2x medianę.

## Krok 4 — Dodatkowy kontekst

Zapytaj: "Czy jest coś ważnego, co powinienem wiedzieć o tym koncie? Np. sezonowość, marża, planowane zmiany, wrażliwość cenowa. Możesz pominąć."

## Krok 5 — Generuj reguły i safety

```python
from bdos.core.onboarding import (
    metrics_from_report, generate_rules,
    calculate_safety_limits, build_account_data,
)

metrics = metrics_from_report(report)  # z raportu otwarcia (krok 1), bez dodatkowego API call

rules = generate_rules(
    metrics,
    goal=goal,              # "ecommerce" / "lead_gen" / "brand"
    target_cpa=target_cpa,  # float lub None
    target_roas=target_roas,  # float lub None
)

safety = calculate_safety_limits(report.daily_avg_cost, account.currency)
```

Pokaż podsumowanie:
- Tabela reguł (nazwa, severity, encja, warunek)
- Limity bezpieczeństwa (max zmiana%, confirm powyżej, mutacje/h)

## Krok 6 — Zapisz do accounts.yaml

```python
from datetime import date

profile = {
    "goal": goal,
    "target_cpa": target_cpa,
    "target_roas": target_roas,
    "notes": notes,  # kontekst od użytkownika
    "onboarded_at": date.today().isoformat(),
}

account_data = build_account_data(
    account.id, account.name, account.currency, rules,
    mcc_id=account.mcc_id, profile=profile, safety=safety,
)
registry.save_account(account.alias, account_data)
```

## Krok 7 — Baseline snapshot

```python
from bdos.core.store import Store

store = Store()
today = date.today().isoformat()
period_key = f"diag_baseline_{today}"

# Użyj danych z raportu otwarcia jako baseline
for camp in report.top_campaigns:
    store.snapshot_save(account.id, "campaigns", camp["name"], period_key, camp)
```

## Krok 8 — Podsumowanie i kontynuacja

Pokaż podsumowanie konfiguracji, potem wyjaśnij **prostym językiem**:

---

**Konto skonfigurowane!**

System teraz:
- **Monitoruje** Twoje kampanie wg ustawionych reguł i alertów
- **Uczy się** z każdej analizy i optymalizacji — im więcej pracujesz z kontem, tym trafniejsze sugestie
- **Pamięta historię** zmian — możesz w każdej chwili sprawdzić co się zmieniło i jaki miało efekt

Napisz np. *"Zdiagnozuj konto"* — zobaczysz które kampanie wymagają uwagi.

---

Jeśli ta procedura została uruchomiona z diagnozy — kontynuuj diagnostykę. Jeśli z query — kontynuuj zapytanie.

## Ważne

- NIE pomijaj żadnego kroku — użytkownik musi widzieć raport i zatwierdzić cel/targety
- Zaproponuj konkretne wartości KPI na podstawie median (użytkownik może zmienić)
- Kontekst (krok 4) jest opcjonalny — nie naciskaj jeśli użytkownik chce pominąć
- Wszystkie komunikaty w języku branży reklamowej, nie technicznym
