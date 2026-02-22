---
description: Use when user wants to add, configure, or onboard a Google Ads account
---

Dodaj nowe konto Google Ads do systemu i od razu rozpocznij konfigurację.

**BEZPIECZEŃSTWO: NIGDY nie czytaj, nie wyświetlaj ani nie pytaj o zawartość pliku `credentials.yaml`.** Możesz tylko sprawdzić czy plik istnieje (`test -f`). Credentials to dane poufne — Claude nie powinien ich widzieć.

Jeśli ~/.bdos/credentials.yaml nie istnieje — powiedz że najpierw trzeba uzupełnić dane wg instrukcji w README.md i uruchomić `bdos auth`.

## Stan systemu

Uruchom skrypt żeby sprawdzić stan systemu:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
r = Registry()
accs = r.all()
mcc = {a.mcc_id for a in accs if a.mcc_id}
print(f"Kont w systemie: {len(accs)}")
for m in mcc:
    print(f"MCC: {m}")
if not mcc:
    print("MCC: brak")
print("---")
for a in accs:
    print(f"- {a.name} (ID: {a.id})")
if not accs:
    print("Brak kont")
```

## Ustal skąd dodać konta

**Jeśli MCC jest znane** (widoczne powyżej) → od razu przejdź do Flow A z tym MCC ID. NIE pytaj o ID.

**Jeśli brak kont w systemie** → zapytaj: **MCC (menedżer z wieloma kontami) czy pojedyncze konto?**
- MCC → zapytaj o ID konta MCC (10 cyfr, bez myślników) → Flow A
- Pojedyncze → Flow B

---

## Flow A — Konta z MCC

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.onboarding import list_mcc_accounts, enrich_accounts_with_metrics, make_alias, build_account_data_light
from bdos.core.registry import Registry

registry = Registry()
existing_ids = {acc.id for acc in registry.all()}

mcc_info = list_mcc_accounts(mcc_id, registry.credentials)

# Odfiltruj konta już dodane
new_accounts = [acc for acc in mcc_info.accounts if acc["id"] not in existing_ids]

if not new_accounts:
    print("Wszystkie konta z tego MCC są już dodane!")
else:
    # Wzbogać o metryki 30d i posortuj po koszcie
    enriched = enrich_accounts_with_metrics(new_accounts, registry.credentials, mcc_id)
    print(f"Nowych kont do dodania: {len(enriched)}")
    for acc in enriched:
        labels = ", ".join(acc.get("labels", [])) or "—"
        print(f"{acc['name']} | {acc['cost_30d']} {acc['currency']} | {acc['clicks_30d']} kliknięć | {acc['conversions_30d']} konw. | {acc['conv_value_30d']} {acc['currency']} wart. | {labels}")
```

Pokaż **jedną tabelę** posortowaną od największego kosztu:

| Nazwa | Koszt (30d) | Kliknięcia | Konwersje | Wart. konwersji | Etykiety |
|-------|-------------|------------|-----------|-----------------|----------|

Zasady wyświetlania:
- **Bez ID, bez waluty w osobnej kolumnie** — walutę dopisuj do kwot (np. "12 450 PLN")
- **NIE rozbijaj na grupy** (kraje, branże, PL/zagraniczne) — jedna tabela, sortuj po koszcie
- Konta bez wydatków na dole z adnotacją "(brak wydatków w 30d)"
- Jeśli są konta wyłączone/niedostępne — wspomnij krótko na końcu, nie rób osobnej tabeli
- Jeśli użytkownik ma już konta w systemie, powiedz ile: "Masz już 31 kont. Znalazłem jeszcze X do dodania:"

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

I **natychmiast uruchom procedurę konfiguracji** (skill bdos-setup) dla dodanego konta. Jeśli dodano wiele kont — zapytaj od którego zacząć.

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
- **Wywoływaj TYLKO gotowe funkcje z `bdos.core.onboarding`** — NIE pisz logiki API inline, NIE pisz własnych zapytań GAQL
- **Po dodaniu konta OD RAZU uruchom konfigurację (bdos-setup)** — nie każ użytkownikowi robić tego osobno
- **NIE rozbijaj tabeli** na grupy/kraje/typy — zawsze jedna tabela posortowana po koszcie
