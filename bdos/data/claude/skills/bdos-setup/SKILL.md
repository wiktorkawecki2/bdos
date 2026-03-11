---
description: Konfiguracja konta — reguły, cele, KPI, kontekst biznesowy
---

Konfiguracja konta Google Ads — ustaw reguły, cele, KPI i kontekst biznesowy.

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

**KRYTYCZNE — WYKONUJ KROK PO KROKU, NIE POMIJAJ:**
1. Raport otwarcia
2. Cel biznesowy
3. Targetowe KPI
4. **Analiza sezonowości (automatyczna — NIE pytaj, URUCHOM kod)**
5. Generuj reguły i safety
6. Zapisz do accounts.yaml
7. Podsumowanie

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

### Krok 4 — Analiza sezonowości (OBOWIĄZKOWY — NIE POMIJAJ)

**URUCHOM KOD PONIŻEJ — nie pytaj użytkownika o sezonowość, wykryj ją automatycznie** na podstawie danych historycznych:

```python
from bdos.core.onboarding import detect_seasonality

seasonality = detect_seasonality(account.id, creds, account.mcc_id, months=36)
```

Pokaż wynik w tabelce — indeks miesięczny (100% = średnia roczna):

| Miesiąc | Indeks | Koszt śr. | Wartość śr. | ROAS śr. |
|---------|--------|-----------|-------------|----------|

- **Indeks > 120%** = szczyt sezonu (pogrubiony)
- **Indeks < 80%** = dołek (kursywa)

Jeśli `seasonality.has_seasonality == True` — pokaż szczyty i dołki, poinformuj użytkownika.
Jeśli `False` — napisz "Brak wyraźnej sezonowości — stabilna sprzedaż przez cały rok."

Potem zapytaj: "Czy jest coś jeszcze, co powinienem wiedzieć? Np. marża, planowane zmiany. Możesz pominąć."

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

Połącz notatki sezonowości (`seasonality.notes`) z ewentualnymi notatkami użytkownika:

```python
from datetime import date

# Połącz sezonowość + notatki użytkownika
all_notes = seasonality.notes
if user_notes:  # jeśli użytkownik dodał coś w kroku 4
    all_notes = f"{all_notes} {user_notes}"

# Indeksy sezonowe do profilu (do proaktywnych insightów w diagnostyce)
seasonality_index = {str(m): d["index"] for m, d in seasonality.by_month.items()} if seasonality.has_seasonality else {}

# Dane z poprzedniego roku (conv_value per miesiąc) — do konkretnych porównań w insightach
last_year_monthly = {str(m): v for m, v in seasonality.last_year_monthly.items()} if seasonality.last_year_monthly else {}

profile = {
    "goal": goal or "",
    "target_cpa": target_cpa,
    "target_roas": target_roas,
    "notes": all_notes,
    "onboarded_at": date.today().isoformat(),
    "seasonality": seasonality_index,
    "last_year_monthly": last_year_monthly,
}

account_data = build_account_data(
    account.id, account.name, account.currency, rules,
    mcc_id=account.mcc_id, profile=profile, safety=safety,
)
registry.save_account(account.alias, account_data)
```

### Krok 7 — Podsumowanie i kontynuacja

Pokaż podsumowanie konfiguracji, potem wyjaśnij **prostym językiem**:

---

**Konto skonfigurowane!**

Reguły zapisane. Gdy napiszesz *"Zdiagnozuj konto"* — system sprawdzi kampanie wg tych progów i pokaże co wymaga uwagi. Każda zmiana na koncie jest oznaczana etykietą BDOS.

**Dodatkowe instrukcje** — jeśli masz preferencje, które BDOS ma zawsze uwzględniać (np. *"zawsze pokazuj dane w PLN"*, *"przy analizie skupiaj się na ROAS"*, *"nie proponuj zmian budżetów bez mojej zgody"*) — wpisz je do pliku `my/CLAUDE.md`. To Twój plik, aktualizacje go nie nadpiszą. Po edycji odpal `bdos update --regenerate`.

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
