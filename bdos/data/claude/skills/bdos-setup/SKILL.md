---
description: Use when user wants to set up, configure, or edit rules, goals, KPIs, or business context for a Google Ads account
---

Konfiguracja konta Google Ads — ustaw reguły, cele, KPI i kontekst biznesowy.

Przed analizą przeczytaj `bdos/data/knowledge-diagnostics.md` — zawiera instrukcje analizy (enumy, gdzie szukać lokalizacji per typ kampanii, zasady filtrowania).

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

Zapytaj użytkownika o które konto chodzi. Pokaż **tabelkę** z kolumnami: Konto | Reguły (ustalone / brak). NIE pokazuj aliasów.

---

## Rozgałęzienie — co dalej?

Po wybraniu konta sprawdź czy ma reguły:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
registry = Registry()
account = registry.get(alias)
has_rules = account.configured and len(account.rules) > 0
```

- **Jeśli konto NIE MA reguł** (`has_rules == False`) → przejdź do **Sekcja A: Pełna konfiguracja**
- **Jeśli konto MA reguły** (`has_rules == True`) → przejdź do **Sekcja B: Pokaż i edytuj reguły**

---

## Sekcja A: Pełna konfiguracja (konto bez reguł)

Przeprowadza pełną konfigurację: raport otwarcia, cel, targety, reguły, safety.

### Krok 1 — Raport otwarcia

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.onboarding import fetch_opening_report
from bdos.core.registry import Registry

registry = Registry()
creds = registry.credentials
account = registry.get(alias)  # alias podany przez użytkownika lub kontekst

report = fetch_opening_report(account.id, creds, account.mcc_id)
```

**OpeningReport — API (NIE zgaduj!):**
- `report.type_summaries` → list[CampaignTypeSummary] — per typ kampanii:
  - `.campaign_type`, `.count`, `.active`, `.paused`, `.cost`, `.conversions`, `.conv_value`
- `report.top_campaigns` → list[dict] — top kampanie po wydatkach
- `report.medians` → dict: `med_cpa`, `med_roas`, `med_cpc`, `med_cost`
- `report.obvious_issues` → list[str]
- `report.total_cost`, `report.total_conversions`, `report.daily_avg_cost`

**Nad każdą tabelką** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*

Pokaż raport w tabelkach:
- **Struktura konta** — tabela z `report.type_summaries` (typ, aktywne, wstrzymane, koszt, konwersje, wartość)
- **Top 5 kampanii** z `report.top_campaigns` (nazwa, typ, koszt, konwersje, CPA, ROAS%)
- **Mediany** z `report.medians` (CPA, ROAS, CPC, koszt)
- **Oczywiste problemy** z `report.obvious_issues` (jeśli są)

### Krok 2 — Cel biznesowy

Zapytaj: **Jaki jest główny cel tego konta?**
- **E-commerce** — sprzedaż online, ROAS jest kluczowy
- **Lead generation** — pozyskiwanie leadów/zapytań, CPA jest kluczowy
- **Brand** — budowanie rozpoznawalności, Impression Share jest kluczowy

### Krok 3 — Targetowe KPI

Zależnie od celu zapytaj o target:
- **E-commerce**: "Jaki ROAS% jest Twoim celem? (np. 500%)" — zaproponuj medianę z raportu jeśli użytkownik nie wie. Opcjonalnie: targetowy CPA.
- **Lead gen**: "Jaki CPA jest Twoim celem? (np. 80 PLN)" — zaproponuj medianę z raportu.
- **Brand**: "Jaki maksymalny CPA akceptujesz jako safety net?" — zaproponuj 2x medianę.

### Krok 4 — Dodatkowy kontekst

Zapytaj: "Czy jest coś ważnego, co powinienem wiedzieć o tym koncie? Np. sezonowość, marża, planowane zmiany, wrażliwość cenowa. Możesz pominąć."

### Krok 5 — Generuj reguły i safety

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

### Krok 6 — Zapisz do accounts.yaml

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

### Krok 7 — Baseline snapshot

```python
from bdos.core.store import Store

store = Store()
today = date.today().isoformat()
period_key = f"diag_baseline_{today}"

# Użyj danych z raportu otwarcia jako baseline
for camp in report.top_campaigns:
    store.snapshot_save(account.id, "campaigns", camp["name"], period_key, camp)
```

### Krok 8 — Podsumowanie i kontynuacja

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

---

## Sekcja B: Pokaż i edytuj reguły (konto z regułami)

1. Wczytaj konto z ~/.bdos/accounts.yaml (klucz = alias)
2. Pokaż aktualne reguły w czytelnej formie:

   HIGH: CPA za wysokie — campaigns — cpa > 150
   HIGH: Marnowanie na frazy — search_terms — cost > 80 AND conversions = 0
   MEDIUM: Ograniczenie budżetowe — campaigns — search_lost_is_budget > 15
   LOW: Słaby CTR — campaigns — ctr < 0.02 AND impressions > 1000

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

---

## Ważne

- NIE pomijaj żadnego kroku w Sekcji A — użytkownik musi widzieć raport i zatwierdzić cel/targety
- Zaproponuj konkretne wartości KPI na podstawie median (użytkownik może zmienić)
- Kontekst (krok 4) jest opcjonalny — nie naciskaj jeśli użytkownik chce pominąć
- Wszystkie komunikaty w języku branży reklamowej, nie technicznym
