---
description: Use when user asks about change history, what changed on account, who made changes, recent modifications, or wants to review what happened on the account
---

Historia zmian na koncie Google Ads — kto co zmienił, kiedy, jakie wartości.

## Konta w systemie

Uruchom skrypt żeby pobrać listę kont:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias})")
if not accs:
    print("Brak kont w systemie")
```

Zapytaj użytkownika które konto sprawdzić (pokaż **nazwy** kont, NIE aliasy).

## Użycie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")

# Ostatnie 30 dni zmian
result = ctx.engine.execute(
    entity="change_history",
    days=30,
    limit=100,
)
for row in result.data:
    print(f"{row['change_time']} | {row['operation']} | {row['resource_type']} | {row['campaign']} | {row['user_email']} | {row['client_type']}")
```

## Co pokazać użytkownikowi

Pogrupuj zmiany i pokaż w tabelkach:

1. **Podsumowanie** — ile zmian, per typ (create/update/remove), per źródło (UI/API/Editor/Scripts)
2. **Ostatnie zmiany** — chronologicznie, z kampanią, typem zasobu, operacją, kto
3. **Zmiany per kampania** — ile modyfikacji per kampania, jakie typy zmian

## Filtrowanie

Użytkownik może pytać o:
- "Co się zmieniło na koncie w ostatnim tygodniu" → days=7
- "Kto zmieniał kampanię X" → filtruj po campaign name
- "Jakie zmiany zrobił skrypt" → filtruj po client_type = google_ads_scripts
- "Pokaż zmiany budżetów" → filtruj po resource_type = campaign_budget
- "Co zmieniło BDOS" → changes_by_label("BDOS:DD.MM")

## Zmiany BDOS (po etykiecie)

```python
changes = ctx.engine.changes_by_label("BDOS:22.02", days=30)
for c in changes:
    print(f"{c['change_time']} | {c['operation']} | {c['resource_type']} | {c['campaign']}")
```

## Porównanie metryk przed/po zmianie

Gdy użytkownik pyta "jaki efekt miała zmiana X":
1. Znajdź datę zmiany z change_history
2. Pobierz metryki za 7 dni PRZED zmianą
3. Pobierz metryki za 7 dni PO zmianie
4. Porównaj i pokaż delta

```python
# Metryki przed zmianą
before = ctx.engine.execute(
    entity="campaigns", metrics=["cost", "conversions", "conv_value"],
    filters=["name = 'Nazwa kampanii'"],
    date_from="2026-02-01", date_to="2026-02-07",
)
# Metryki po zmianie
after = ctx.engine.execute(
    entity="campaigns", metrics=["cost", "conversions", "conv_value"],
    filters=["name = 'Nazwa kampanii'"],
    date_from="2026-02-08", date_to="2026-02-14",
)
```

## client_type — kto zmienił

| Wartość | Źródło |
|---------|--------|
| google_ads_web_client | Google Ads UI (ręcznie) |
| google_ads_api | API (BDOS lub inne narzędzia) |
| google_ads_editor | Google Ads Editor |
| google_ads_scripts | Google Ads Scripts |
| google_ads_recommendations | Automatyczne rekomendacje Google |
| google_ads_automated_rule | Reguły automatyczne |
| google_ads_bulk_upload | Bulk upload |
| google_ads_mobile_app | Aplikacja mobilna |

## Ważne

- change_history nie ma metryk — to log zmian, nie raport wydajności
- Nie pokazuj aliasów kont — pokazuj nazwę konta
- `change_event.change_resource_name` = ścieżka do zmienionego zasobu (np. `customers/123/campaigns/456`)
- `change_event.resource_name` = ID samego change_eventu (nie zasobu!)
