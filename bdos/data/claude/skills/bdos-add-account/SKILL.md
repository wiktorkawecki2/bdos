---
description: Use when user wants to add, configure, or onboard a Google Ads account
---

Dodaj nowe konto Google Ads do systemu i od razu rozpocznij konfigurację.

**BEZPIECZEŃSTWO: NIGDY nie czytaj, nie wyświetlaj ani nie pytaj o zawartość pliku `credentials.yaml`.** Możesz tylko sprawdzić czy plik istnieje (`test -f`). Credentials to dane poufne — Claude nie powinien ich widzieć.

Jeśli ~/.bdos/credentials.yaml nie istnieje — powiedz że najpierw trzeba uzupełnić dane wg instrukcji w README.md i uruchomić `bdos auth`.

## Krok 1 — Typ konta

Zapytaj na początku: **MCC (menedżer z wieloma kontami) czy pojedyncze konto?**

---

## Flow A — Konto MCC

Zapytaj tylko o **ID konta MCC** (10 cyfr, bez myślników).

```python
from bdos.core.onboarding import list_mcc_accounts, enrich_accounts_with_metrics, make_alias, build_account_data_light
from bdos.core.registry import Registry

registry = Registry()
mcc_info = list_mcc_accounts(mcc_id, registry.credentials)
# Wzbogać o metryki 30d i posortuj po koszcie
enriched = enrich_accounts_with_metrics(mcc_info.accounts, registry.credentials, mcc_id)
```

Pokaż **jedną tabelę** posortowaną od największego kosztu:

| Nazwa | Koszt (30d) | Kliknięcia | Konwersje | Wart. konwersji | Etykiety |
|-------|-------------|------------|-----------|-----------------|----------|

- **Bez ID, bez waluty** — użytkownik nie potrzebuje ich na tym etapie
- Koszt formatuj z walutą konta (np. "12 450 PLN")
- Konta z zerowymi wydatkami grupuj na dole z adnotacją "(brak wydatków w ostatnich 30 dniach)"

Zapytaj które dodać (wszystkie, po etykiecie, wybrane).

Dla wybranych kont — lekkie dodanie:

```python
for acc in enriched:  # lub wybrane konta
    alias = make_alias(acc["name"])
    account_data = build_account_data_light(
        acc["id"], acc["name"], acc["currency"], mcc_id=mcc_id,
    )
    registry.save_account(alias, account_data)
```

Pokaż podsumowanie dodanych kont (nazwa + koszt 30d).

---

## Flow B — Pojedyncze konto

Zapytaj tylko o **ID konta** (10 cyfr, bez myślników). Nazwa i waluta zostaną pobrane automatycznie z API.

```python
from bdos.core.onboarding import fetch_account_info, make_alias, build_account_data_light
from bdos.core.registry import Registry

registry = Registry()
info = fetch_account_info(account_id, registry.credentials)
alias = make_alias(info.name)
account_data = build_account_data_light(
    info.account_id, info.name, info.currency,
)
registry.save_account(alias, account_data)
```

Pokaż dane: nazwę, ID, walutę.

---

## Na koniec — OD RAZU przejdź do konfiguracji

**NIE mów "przy pierwszym użyciu zostanie skonfigurowane"** — skonfiguruj TERAZ.

Po dodaniu konta (lub kont) od razu powiedz:

> Konto dodane! Zanim zaczniemy — muszę poznać Twoje cele, żeby dopasować system do Twojego konta.

I **natychmiast uruchom procedurę first-login** (skill bdos-first-login) dla dodanego konta. Jeśli dodano wiele kont — zapytaj od którego zacząć.

Po konfiguracji wyjaśnij **prostym językiem**:

---

Od tego momentu system **uczy się Twojego konta** — każda analiza, diagnoza i optymalizacja jest zapisywana. Im więcej pracujesz z kontem, tym lepsze sugestie dostajesz:
- Rozpoznaje wzorce (np. "w poniedziałki CPA rośnie o 20%")
- Pamięta Twoje progi i preferencje
- Podpowiada co sprawdzić na podstawie historii zmian

Napisz np. *"Zdiagnozuj konto"* albo *"Pokaż wyniki za ostatni tydzień"* — i zaczynamy.

---

## Ważne

- **NIGDY nie pokazuj aliasu** użytkownikowi — to wewnętrzny identyfikator, nic mu nie mówi. Pokazuj nazwę konta.
- NIE pytaj o alias, nazwę ani walutę — system pobiera je automatycznie z API
- Wywoływaj gotowe funkcje z `bdos.core.onboarding` — NIE pisz logiki API inline
- **Po dodaniu konta OD RAZU uruchom first-login** — nie każ użytkownikowi robić tego osobno
