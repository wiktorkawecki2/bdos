---
description: "Zadania i checklisty per konto — todo list, periodic checklists, kalendarz"
---

Zarządzanie zadaniami i checklistami na kontach Google Ads.

## Moduł Python

Wszystkie operacje przez `bdos.tools.todos`:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import (
    add_task, complete_task, remove_task, get_tasks,
    get_overdue, get_due_this_week, get_due_next_week, get_no_date,
    add_checklist_item, remove_checklist_item, set_checklist,
    get_checklist_status, toggle_checklist_item,
    summary,
)
```

## Wyświetlanie widoku /bdos-todo

Gdy użytkownik pisze `/bdos-todo` lub "pokaż zadania" — pokaż pełny widok:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import (
    get_overdue, get_due_this_week, get_due_next_week, get_no_date,
    get_checklist_status, summary,
)
from datetime import date, timedelta

today = date.today()
s = summary()

overdue = get_overdue()
this_week = get_due_this_week()
next_week = get_due_next_week()
no_date = get_no_date()

# Daty tygodnia
monday = today - timedelta(days=today.weekday())
sunday = monday + timedelta(days=6)
next_mon = monday + timedelta(weeks=1)
next_sun = next_mon + timedelta(days=6)

print(f"Zadania — {today.strftime('%d.%m.%Y')}")
print()

# Zaległe
print("ZALEGŁE:")
if overdue:
    for t in overdue:
        p = " [HIGH]" if t.get("priority") == "high" else ""
        print(f"  !! {t['account']} — {t['title']} ({t['due']}){p}")
else:
    print("  (brak)")
print()

# Ten tydzień
print(f"TEN TYDZIEŃ ({monday.strftime('%d.%m')} – {sunday.strftime('%d.%m')}):")
if this_week:
    for t in this_week:
        p = " [HIGH]" if t.get("priority") == "high" else ""
        print(f"  [ ] {t['account']} — {t['title']} ({t['due']}){p}")
else:
    print("  (brak)")
print()

# Następny tydzień
print(f"NASTĘPNY TYDZIEŃ ({next_mon.strftime('%d.%m')} – {next_sun.strftime('%d.%m')}):")
if next_week:
    for t in next_week:
        p = " [HIGH]" if t.get("priority") == "high" else ""
        print(f"  [ ] {t['account']} — {t['title']} ({t['due']}){p}")
else:
    print("  (brak)")
print()

# Bez terminu
if no_date:
    print("BEZ TERMINU:")
    for t in no_date:
        p = " [HIGH]" if t.get("priority") == "high" else ""
        print(f"  [ ] {t['account']} — {t['title']}{p}")
    print()

# Checklisty
LABELS = {"weekly": "TYGODNIOWY", "monthly": "MIESIĘCZNY", "quarterly": "KWARTALNY"}
MONTHS_PL = {1:'styczeń',2:'luty',3:'marzec',4:'kwiecień',5:'maj',6:'czerwiec',
             7:'lipiec',8:'sierpień',9:'wrzesień',10:'październik',11:'listopad',12:'grudzień'}

for period in ["weekly", "monthly", "quarterly"]:
    status = get_checklist_status(period)
    if not status:
        continue
    done_count = sum(1 for s in status if s["done"])
    label = LABELS[period]
    extra = ""
    if period == "monthly":
        extra = f" — {MONTHS_PL[today.month]}"
    elif period == "quarterly":
        q = (today.month - 1) // 3 + 1
        extra = f" — Q{q}"
    print(f"CHECKLIST {label}{extra} ({done_count}/{len(status)}):")
    for s in status:
        mark = "[x]" if s["done"] else "[ ]"
        print(f"  {mark} {s['item']}")
    print()
```

Sformatuj output jako tabelki/listy w odpowiedzi do użytkownika.

## Dodawanie zadań

Gdy użytkownik mówi np. "Dodaj zadanie na konto X: sprawdzić CPA do piątku":

1. Wyciągnij: **konto** (alias), **tytuł**, **termin** (due)
2. Jeśli użytkownik mówi "do piątku" / "na koniec miesiąca" — przelicz na datę ISO
3. **ZAWSZE zapytaj o priorytet** jeśli użytkownik go nie podał: "Normalny czy pilny?" Jeśli mówi "pilne" / "ważne" / "high" → `high`, inaczej `normal`

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import add_task

task = add_task(
    account="alias-konta",
    title="Sprawdzić CPA kampanii Brand",
    due="2026-03-01",        # None jeśli bez terminu
    priority="high",          # "high" lub "normal"
    note="Po weryfikacji ROAS",  # opcjonalne
)
print(f"Dodano: {task['title']} → {task['account']} (termin: {task['due']})")
```

## Oznaczanie jako zrobione

"Zrobione: sprawdzić CPA na koncie X":

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import complete_task

result = complete_task("alias-konta", "sprawdzić CPA")
if result:
    print(f"Oznaczono jako zrobione: {result['title']}")
else:
    print("Nie znaleziono takiego zadania.")
```

## Usuwanie zadań

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import remove_task

result = remove_task("alias-konta", "sprawdzić CPA")
```

## Zarządzanie checklistami

### Ustawienie checklisty

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import set_checklist

set_checklist("monthly", [
    "Raport wyników dla klienta",
    "Analiza cenowa (Price Panda)",
    "Przegląd bid strategy",
    "Wykluczenia geo — sprawdź user locations",
])
```

### Dodanie pozycji

```python
from bdos.tools.todos import add_checklist_item
add_checklist_item("weekly", "Przegląd search terms — nowe wykluczenia")
```

### Usunięcie pozycji

```python
from bdos.tools.todos import remove_checklist_item
remove_checklist_item("monthly", "analiza cenowa")
```

### Oznaczenie pozycji jako zrobionej

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import toggle_checklist_item

# Oznacz jako zrobione
toggle_checklist_item("monthly", "raport wyników", done=True)

# Odznacz
toggle_checklist_item("monthly", "raport wyników", done=False)
```

## Auto-reset checklist

Checklisty resetują się automatycznie:
- **weekly** — nowy tydzień (ISO week) = reset
- **monthly** — nowy miesiąc = reset
- **quarterly** — nowy kwartał = reset

Nie trzeba nic robić — `get_checklist_status()` sam wykrywa zmianę okresu.

## Filtrowanie po koncie

"Pokaż zadania na koncie X":

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import get_tasks

tasks = get_tasks(account="alias-konta")
for t in tasks:
    due = t.get("due") or "brak terminu"
    print(f"[ ] {t['title']} ({due})")
```

## Template: comiesięczna rutyna PMax/Shopping

Gdy użytkownik mówi „ustaw miesięczną checklistę PMax" lub „comiesięczna rutyna Shopping" — zaproponuj gotowy template z knowledge-pmax-shopping.md § 18:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.tools.todos import set_checklist

set_checklist("monthly", [
    "Tydzień 1: Analiza search terms + wykluczenia",
    "Tydzień 1: Analiza produktów — profitable/costly/zombie",
    "Tydzień 2: Przegląd placementów PMax (breakdown na kanały)",
    "Tydzień 2: Weryfikacja AI Max",
    "Tydzień 3: Analiza tytułów produktów vs search terms — optymalizacja feedu",
    "Tydzień 3: Analiza change history — kto co zmienił",
    "Tydzień 4: Przegląd optymalizatorów — przeskok wyżej?",
    "Tydzień 4: Przegląd budżetów — IS lost budget, skalowanie",
])
```

**Proponuj ten template** gdy:
- Konto ma kampanie PMax/Shopping i nie ma jeszcze checklisty monthly
- Użytkownik pyta o comiesięczny przegląd konta
- Po onboardingu konta z PMax/Shopping (`/bdos-setup`)

Użytkownik może dostosować listę przed ustawieniem.

## Zadania po diagnostyce

Po każdej diagnostyce (`/bdos-check`) — jeśli znajdziesz problemy wymagające działania, **zaproponuj dodanie zadań**:

> Znalazłem 3 problemy wymagające działania. Chcesz dodać je jako zadania?
>
> 1. alias-konta — Wykluczyć frazy brandowe konkurencji (HIGH)
> 2. alias-konta — Podnieść budżet PMax o 15% (po 3 dniach obserwacji)
> 3. alias-konta — Sprawdzić geo targeting (PRESENCE_OR_INTEREST)

Jeśli użytkownik się zgodzi — dodaj zadania z odpowiednimi priorytetami i terminami.
