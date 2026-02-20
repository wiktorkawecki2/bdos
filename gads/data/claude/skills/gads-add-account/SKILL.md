---
description: Use when user wants to add, configure, or onboard a Google Ads account
---

Dodaj nowe konto Google Ads do systemu (lekkie dodanie — konfiguracja przy pierwszym użyciu).

Jeśli ~/.gads/credentials.yaml nie istnieje — powiedz że najpierw trzeba uruchomić `gads setup`.

## Krok 1 — Typ konta

Zapytaj na początku: **MCC (menedżer z wieloma kontami) czy pojedyncze konto?**

---

## Flow A — Konto MCC

Zapytaj tylko o **ID konta MCC** (10 cyfr, bez myślników).

```python
from gads.core.onboarding import list_mcc_accounts, make_alias, build_account_data_light
from gads.core.registry import Registry

registry = Registry()
mcc_info = list_mcc_accounts(mcc_id, registry.credentials)
```

Pokaż listę kont z etykietami. Zapytaj które dodać (wszystkie, po etykiecie, wybrane).

Dla wybranych kont — lekkie dodanie:

```python
for acc in selected_accounts:
    alias = make_alias(acc["name"])
    account_data = build_account_data_light(
        acc["id"], acc["name"], acc["currency"], mcc_id=mcc_id,
    )
    registry.save_account(alias, account_data)
```

Pokaż podsumowanie (tabela: alias, nazwa, waluta, status).

---

## Flow B — Pojedyncze konto

Zapytaj tylko o **ID konta** (10 cyfr, bez myślników). Nazwa i waluta zostaną pobrane automatycznie z API.

```python
from gads.core.onboarding import fetch_account_info, make_alias, build_account_data_light
from gads.core.registry import Registry

registry = Registry()
info = fetch_account_info(account_id, registry.credentials)
alias = make_alias(info.name)
account_data = build_account_data_light(
    info.account_id, info.name, info.currency,
)
registry.save_account(alias, account_data)
```

Pokaż dane: alias, nazwę, walutę.

---

## Na koniec

Powiedz: **"Konto dodane. Przy pierwszym użyciu (diagnoza, analiza) zostanie automatycznie skonfigurowane — zapytam o cel biznesowy i targetowe KPI."**

## Ważne

- NIE pytaj o alias, nazwę ani walutę — system pobiera je automatycznie z API
- Wywoływaj gotowe funkcje z `gads.core.onboarding` — NIE pisz logiki API inline
- Konto dodawane jest z `configured: False` — reguły i safety zostaną ustawione przy first login
- NIE pobieraj metryk ani nie generuj reguł na tym etapie
