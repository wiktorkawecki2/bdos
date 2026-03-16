---
description: Historia zmian na koncie Google Ads — kto, co i kiedy zmienił
---

Historia zmian na koncie Google Ads — kto co zmienił, kiedy, jakie wartości.

## Konta w systemie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
# Pokaż użytkownikowi nazwy kont (NIE aliasy). Zapytaj które sprawdzić.
```

## Pobranie zmian

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
account = ctx.account

result = ctx.engine.execute(entity="change_history", days=29, limit=100)
# Klucze w result.data: change_time, operation, resource_type, campaign, user_email, client_type
```

## Kontekst konta — uwzględniaj przy analizie zmian

Sprawdź `ctx.context` — odnieś zmiany do konfiguracji konta:
- **Reguły** (`account.rules`) → jeśli zmiana dotyczy kampanii z alertem (np. CPA powyżej progu) — zaznacz: "ta kampania ma CPA powyżej celu, zmiana mogła wpłynąć na wynik"
- **Preferencje** (`account.profile.preferences`) → jeśli zmiana łamie preferencję klienta — **oznacz jako red flag** (np. ktoś dodał broad match, a klient tego nie chce)
- **Target ROAS/CPA** → przy zmianach biddingu/budżetu porównaj z celem konta
- **Sezonowość** → przy zmianach budżetu zaznacz czy to szczyt/dołek (kontekst dla decyzji)

## Co pokazać

Pogrupuj i pokaż w tabelkach:

1. **Podsumowanie** — ile zmian, per typ (create/update/remove), per źródło (UI/API/Editor/Scripts)
2. **Ostatnie zmiany** — chronologicznie, z kampanią, typem zasobu, operacją, kto
3. **Zmiany per kampania** — ile modyfikacji, jakie typy zmian

## Filtrowanie

- "Co się zmieniło w ostatnim tygodniu" → `days=7`
- "Kto zmieniał kampanię X" → filtruj po `campaign`
- "Jakie zmiany zrobił skrypt" → filtruj po `client_type = google_ads_scripts`
- "Pokaż zmiany budżetów" → filtruj po `resource_type = campaign_budget`
- "Co zmieniło BDOS" → `changes_by_label("BDOS:DD.MM")`

## Zmiany BDOS (po etykiecie)

Etykieta ma format `BDOS:DD.MM` — zapytaj użytkownika o datę lub pobierz listę etykiet z konta.

```python
from datetime import date
label = f"BDOS:{date.today().strftime('%d.%m')}"  # lub konkretna data od użytkownika
changes = ctx.engine.changes_by_label(label, days=29)
# Klucze: change_time, operation, resource_type, campaign
```

## Porównanie metryk przed/po zmianie

Gdy użytkownik pyta "jaki efekt miała zmiana X":

1. Znajdź datę zmiany z change_history
2. Pobierz metryki za 7 dni PRZED zmianą
3. Pobierz metryki za 7 dni PO zmianie
4. Porównaj i pokaż delta

```python
from datetime import timedelta

change_date = ...  # data z change_history (obiekt date)
before = ctx.engine.execute(
    entity="campaigns", metrics=["cost", "conversions", "conv_value"],
    filters=["name = 'Nazwa kampanii'"],
    date_from=(change_date - timedelta(days=7)).isoformat(),
    date_to=(change_date - timedelta(days=1)).isoformat(),
)
after = ctx.engine.execute(
    entity="campaigns", metrics=["cost", "conversions", "conv_value"],
    filters=["name = 'Nazwa kampanii'"],
    date_from=change_date.isoformat(),
    date_to=(change_date + timedelta(days=6)).isoformat(),
)
```

## Ważne

- **Max 29 dni wstecz** — Google Ads API nie zwraca change_history starszej niż 29 dni. Jeśli użytkownik prosi o dłuższy okres, poinformuj o limicie i użyj `days=29`
- change_history nie ma metryk — to log zmian, nie raport wydajności
- NIE pokazuj aliasów — pokazuj nazwy kont
- `change_event.change_resource_name` = ścieżka do zmienionego zasobu (np. `customers/123/campaigns/456`)
- `change_event.resource_name` = ID samego change_eventu (nie zasobu!)
