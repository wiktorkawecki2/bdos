Dodaj nowe konto Google Ads do systemu.

Jeśli ~/.gads/credentials.yaml nie istnieje — powiedz że najpierw trzeba uruchomić `gads setup`.

## Krok 1 — Typ konta

Zapytaj na początku: **MCC (menedżer z wieloma kontami) czy pojedyncze konto?**

---

## Flow A — Konto MCC

Zapytaj tylko o **ID konta MCC** (10 cyfr, bez myślników).

```python
from gads.core.onboarding import list_mcc_accounts
from gads.core.registry import Registry

registry = Registry()
mcc_info = list_mcc_accounts(mcc_id, registry.credentials)
```

Pokaż listę kont z etykietami. Zapytaj które dodać (wszystkie, po etykiecie, wybrane).

Dla wybranych kont:

```python
from gads.core.onboarding import onboard_mcc_batch

results = onboard_mcc_batch(mcc_id, selected_ids, registry.credentials, mcc_info)
```

Pokaż podsumowanie (tabela: nazwa, waluta, medCPA, medROAS, reguł). Zapytaj o akceptację.

```python
for result in results:
    registry.save_account(result.alias, result.account_data)
```

---

## Flow B — Pojedyncze konto

Zapytaj tylko o **ID konta** (10 cyfr, bez myślników). Nazwa i waluta zostaną pobrane automatycznie z API.

```python
from gads.core.onboarding import onboard_single
from gads.core.registry import Registry

registry = Registry()
result = onboard_single(account_id, registry.credentials)
```

Pokaż pobrane dane: nazwę, walutę, metryki, reguły. Zapytaj o akceptację.

```python
registry.save_account(result.alias, result.account_data)
```

---

## Ważne

- NIE pytaj o alias, nazwę ani walutę — system pobiera je automatycznie z API
- Wywoływaj gotowe funkcje z `gads.core.onboarding` — NIE pisz logiki API inline
- Jeśli result.error nie jest None, pokaż ostrzeżenie że konto zostanie dodane z domyślnymi regułami
