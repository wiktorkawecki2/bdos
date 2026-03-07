---
description: Dodawanie i konfiguracja nowego konta Google Ads
---

Dodaj nowe konto Google Ads do systemu i od razu rozpocznij konfigurację.

## Bezpieczeństwo

**NIGDY nie czytaj, nie wyświetlaj ani nie pytaj o zawartość `credentials.yaml`.** NIE sprawdzaj pliku przez Bash (`test -f`). Walidacja credentials odbywa się TYLKO przez `Registry().credentials` w Pythonie — Pydantic sam wykryje brakujące/puste pola.

## Krok 1 — Stan systemu + walidacja credentials

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
r = Registry()
try:
    r.credentials
    print("CREDENTIALS: OK")
except Exception as e:
    print(f"CREDENTIALS: ERROR — {e}")
accs = r.all()
mcc = {a.mcc_id for a in accs if a.mcc_id}
print(f"Kont: {len(accs)}, MCC: {mcc or 'brak'}")
for a in accs:
    print(f"- {a.name} (ID: {a.id})")
```

**Jeśli output zawiera `CREDENTIALS: ERROR`:**
- Brak pliku → *"Brak pliku `~/.bdos/credentials.yaml`. Uruchom `INSTALUJ.bat` (Windows) lub `bash INSTALUJ.sh` (Mac) z katalogu projektu, albo ręcznie skopiuj szablon: `cp bdos/data/templates/credentials.yaml ~/.bdos/credentials.yaml` i uzupełnij dane, potem `bdos auth`."*
- Pydantic validation error → *"Plik credentials istnieje, ale ma nieprawidłowe lub puste wartości. Uzupełnij dane w `~/.bdos/credentials.yaml` zgodnie z README.md i uruchom `bdos auth`."*

**STOP** — nie kontynuuj do Kroku 2 bez poprawnych credentials.

## Krok 2 — Skąd dodać konta

- **MCC znane** (widoczne powyżej) → od razu Flow A z tym MCC ID. NIE pytaj o ID.
- **Brak kont** → zapytaj: MCC czy pojedyncze konto?
  - MCC → zapytaj o ID (10 cyfr, bez myślników) → Flow A
  - Pojedyncze → Flow B

## Flow A — Konta z MCC

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.onboarding import list_mcc_accounts, enrich_accounts_with_metrics, make_alias, build_account_data_light
from bdos.core.registry import Registry

registry = Registry()
existing_ids = {acc.id for acc in registry.all()}

mcc_info = list_mcc_accounts(mcc_id, registry.credentials)
new_accounts = [acc for acc in mcc_info.accounts if acc["id"] not in existing_ids]

if new_accounts:
    enriched = enrich_accounts_with_metrics(new_accounts, registry.credentials, mcc_id)
    # Klucze: name, cost_30d, currency, clicks_30d, conversions_30d, conv_value_30d, labels
```

Pokaż **jedną tabelę** posortowaną od największego kosztu:

| Nazwa | Koszt (30d) | Kliknięcia | Konwersje | Wart. konwersji | Etykiety |
|-------|-------------|------------|-----------|-----------------|----------|

Zasady:
- **Bez ID** — walutę dopisuj do kwot (np. "12 450 PLN")
- **Jedna tabela** — NIE rozbijaj na grupy/kraje/typy
- Konta bez wydatków na dole z adnotacją "(brak wydatków w 30d)"
- Jeśli użytkownik ma już konta: "Masz już X kont. Znalazłem jeszcze Y do dodania:"

Zapytaj które dodać (wszystkie, po etykiecie, wybrane).

```python
for acc in selected_accounts:
    alias = make_alias(acc["name"])
    account_data = build_account_data_light(acc["id"], acc["name"], acc["currency"], mcc_id=mcc_id)
    registry.save_account(alias, account_data)
```

## Flow B — Pojedyncze konto

Zapytaj tylko o **ID konta** (10 cyfr). Nazwa i waluta pobierane automatycznie z API.

```python
from bdos.core.onboarding import fetch_account_info, make_alias, build_account_data_light
from bdos.core.registry import Registry

registry = Registry()
info = fetch_account_info(account_id, registry.credentials)
alias = make_alias(info.name)
account_data = build_account_data_light(info.account_id, info.name, info.currency)
registry.save_account(alias, account_data)
```

## Po dodaniu — OD RAZU konfiguracja

**NIE mów "przy pierwszym użyciu zostanie skonfigurowane"** — skonfiguruj TERAZ.

> Konto dodane! Zanim zaczniemy — muszę poznać Twoje cele, żeby dopasować system do konta.

**Natychmiast uruchom `/bdos-setup`** dla dodanego konta. Jeśli dodano wiele — zapytaj od którego zacząć.

Po konfiguracji:

> **Konto gotowe!** Reguły i alerty ustawione. Każda zmiana na koncie będzie oznaczana etykietą do śledzenia.
>
> **Dodatkowe instrukcje** — jeśli masz preferencje, które BDOS ma zawsze uwzględniać (np. *"zawsze pokazuj dane w PLN"*, *"skupiaj się na ROAS"*, *"nie proponuj zmian budżetów bez mojej zgody"*) — wpisz je do pliku `my/CLAUDE.md`. To Twój plik, aktualizacje go nie nadpiszą. Po edycji: `bdos update --regenerate`.
>
> Napisz np. *"Zdiagnozuj konto"* albo *"Pokaż wyniki za ostatni tydzień"* — i zaczynamy.

## Ważne

- **NIGDY nie pokazuj aliasu** — pokazuj nazwę konta
- NIE pytaj o alias, nazwę ani walutę — system pobiera z API
- **Wywoływaj TYLKO funkcje z `bdos.core.onboarding`** — NIE pisz logiki API inline
- **Po dodaniu OD RAZU `/bdos-setup`** — nie każ robić osobno
