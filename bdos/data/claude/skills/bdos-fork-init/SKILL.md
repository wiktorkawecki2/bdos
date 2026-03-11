---
description: Fork mode setup — klient tworzy własne repo z aktualizacjami z upstream
---

Procedura inicjalizacji fork mode dla klienta BDOS.

**Kiedy:** Użytkownik chce mieć własne repozytorium GitHub z wersjonowaniem swoich zmian (my/, reguły, rozszerzenia) i możliwością aktualizacji z upstream BDOS.

## Krok 1 — Wyjaśnij co to fork mode

Fork mode to tryb, w którym:
- Masz **własne repozytorium** na GitHubie z pełną kopią BDOS
- Twoje pliki (`my/`, `bdos_config.yaml`) są wersjonowane w git
- **`bdos update`** pobiera aktualizacje z oficjalnego repo (upstream) i merguje do Twojego
- Konflikty w `bdos/` (core) rozwiązuje upstream — Twoje zmiany w core zostaną nadpisane, ale dostaniesz raport

## Krok 2 — Sprawdź wymagania

1. Git zainstalowany i skonfigurowany
2. Konto GitHub
3. BDOS działa (credentials OK, konta dodane)

## Krok 3 — Klient tworzy repo na GitHubie

Powiedz użytkownikowi:

> Stwórz nowe, **prywatne** repozytorium na GitHubie:
> 1. Idź na https://github.com/new
> 2. Nazwa: np. `my-bdos` (dowolna)
> 3. **Private** — Twoje dane reklamowe nie powinny być publiczne
> 4. **NIE** dodawaj README, .gitignore ani licencji — repo musi być puste
> 5. Skopiuj URL repo (np. `https://github.com/twoj-user/my-bdos.git`)

**Czekaj na URL od użytkownika.**

## Krok 4 — Uruchom fork-init

**KRYTYCZNE: MUSISZ uruchomić komendę `bdos fork-init`. NIE rób tego ręcznie (git remote add/rename) — komenda zapisuje config, .gitignore i safety net. Bez niej `bdos update` nie będzie działać.**

```bash
bdos fork-init <URL>
```

To automatycznie:
- Ustawi remoty: `origin` → repo klienta, `upstream` → oficjalne BDOS
- Odkomentuje `my/` i `bdos_config.yaml` w `.gitignore`
- Zapisze `fork.enabled: true` w config
- Doda safety net na credentials

## Krok 5 — Pierwszy commit i push

```bash
git add my/ bdos_config.yaml .gitignore
git commit -m "Initial fork setup"
git push -u origin master
```

**WAŻNE:** Używaj selektywnego `git add` (jak wyżej) — NIE `git add -A`, które może wciągnąć cache, `__pycache__`, `store.db` i inne pliki, które nie powinny trafić do repo.

**Jeśli push się nie powiódł:**
- `remote: Repository not found` → sprawdź URL repo i uprawnienia na GitHubie
- `failed to push` / `rejected` → repo nie jest puste — usuń je na GitHubie i stwórz nowe (puste)
- `Permission denied` → sprawdź czy jesteś zalogowany: `gh auth status` lub ustaw token

## Krok 6 — Zweryfikuj

Sprawdź czy wszystko działa:
```bash
git remote -v
git log --oneline -1
```

Powinieneś widzieć:
- `origin` → Twoje repo
- `upstream` → oficjalne BDOS
- Ostatni commit: "Initial fork setup"

## Krok 7 — Wyjaśnij jak działa aktualizacja

> Od teraz `bdos update` pobiera zmiany z oficjalnego BDOS i merguje do Twojego repo.
>
> **Zasady merge:**
> - Pliki w `bdos/` (core) — upstream zawsze wygrywa. Jeśli edytowałeś coś w core, dostaniesz raport co zostało nadpisane
> - Pliki w `my/` — Twoja wersja wygrywa
> - Przed update zacommituj swoje zmiany
>
> **Codzienny workflow:**
> 1. Pracujesz z BDOS normalnie
> 2. Commituj ważne zmiany: `git add my/ bdos_config.yaml && git commit -m "opis"`
> 3. Push na swoje repo: `git push`
> 4. Gdy wyjdzie update BDOS: `bdos update`
>
> **Gdy coś pójdzie nie tak:**
> - `bdos update --rollback` — przywraca stan sprzed ostatniej aktualizacji
> - Jeśli aktualizacja zostawiła bałagan: `git merge --abort` (podczas trwającego merge) lub `git reset --hard HEAD~1` (po złym merge)

## Bezpieczeństwo

**KRYTYCZNE:**
- Credentials (`~/.bdos/credentials.yaml`) są POZA repo — w katalogu domowym
- `.gitignore` blokuje: `credentials.yaml`, `*.secret`, `**/credentials*`
- **NIGDY** nie commituj tokenów ani kluczy API
