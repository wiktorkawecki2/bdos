# BDOS AI — Changelog

## v1.0.2 (15.03.2026)

### Fork mode — intenty z nadpisanych zmian
- Gdy upstream nadpisuje zmiane klienta w core, automatycznie tworzony intent z celem (z commit message klienta) i kodem
- Claude reimplementuje zmiane na nowym kodzie upstream, rozumiejac cel — nie tylko surowy diff
- Startup banner w fork mode pokazuje tylko intenty z fork_update (source: fork_update)
- `git log --no-merges --first-parent` do wyciagania commit message klienta (pomija merge commity)

### Update — fixy
- `my/.last_update_sha` dodany do `.gitignore` — nie blokuje update
- Auto-untrack `.last_update_sha` w fork_update jesli klient go commitnal wczesniej
- `git config pull.rebase false` ustawiany przez instalator — brak bledow "divergent branches"

## v1.0.1 (15.03.2026)

### Srodowisko Python (uv)
- Nowy menedzer pakietow **uv** — automatyczne pobieranie Python 3.12, izolowane srodowisko `.venv/`, pinowane wersje paczek (`uv.lock`)
- `INSTALUJ.sh` — uv zamiast Homebrew + pip. Krok z Homebrew usuniety z onboardingu
- `INSTALUJ.bat` — uv zamiast winget Python + pip. `.venv\Scripts` dodawane do stalego PATH
- Wrapper `/usr/local/bin/bdos` na macOS — komenda `bdos` dziala globalnie bez aktywacji venv
- Pelna kompatybilnosc wsteczna — obecni klienci bez `.venv` uzywaja pip jako fallback

### Update
- `_find_uv()` — szuka uv w `~/.local/bin` i `~/.cargo/bin` gdy nie ma go w PATH
- `uv sync --all-extras` w updaterze gdy `.venv` istnieje
- `fork_update()` — `uv.lock` i `.python-version` traktowane jako upstream-wins przy konfliktach

### Hooki Claude Code
- `_python_cmd()` — hooki najpierw sprawdzaja `.venv/bin/python` (Mac) i `.venv/Scripts/python` (Windows), potem fallback na PATH

### PDF
- Zmniejszone odstepy naglowkow i separatorow — lepsze uzycie przestrzeni na stronie

### Onboarding
- Zaktualizowane instrukcje Mac i Windows — usunieto kroki Homebrew/winget Python
- Skrocona sekcja bezpieczenstwa — lepsze lamanies stron w PDF

## v1.0.0 (11-12.03.2026)

### Wersja
- Bump do v1.0.0 — pierwsza stabilna wersja

### Bezpieczeństwo i guard
- Pre-tool guard Windows — naprawiony regex dla `python.exe` i sciezek w cudzyslowach
- Pre-tool guard `!=` — eliminacja false positive (guard blokowal poprawne porownania)
- Keyword match type safety — guard ostrzega przed wlaczeniem keyword w zlym match type
- Polityka mutacji — dozwolony `client.mutate()` jako fallback gdy `mutations.py` nie ma danej mutacji (SafetyLimits nadal aktywne)

### Fork mode
- Wykrywanie fork mode — fallback na upstream remote URL gdy config nie ma `fork.enabled` (+ auto-zapis do configu)
- Intenty w fork mode — pominiete w startup bannerze i skill update (niepotrzebne gdy git sledzi zmiany)

### Update
- Regenerate zawsze — `bdos update` odpala regenerate nawet gdy "up to date" (fix po recznym git pull)
- Hooki Python — kolejnosc szukania zmieniona na `python3` > `python3.13` > `python3.12` (fix Homebrew z brakujacymi paczkami)

### Kampanie i mutacje
- Bidding strategy — poprawny odczyt/zapis per typ kampanii (PMax, Search, Shopping, Display) + walidacja wartosci
- RSA — heredoc dla skryptow z tekstem reklam (fix `!` w bash), sprawdzanie wielu ad group, reguly etykiet

### Skille
- bdos-setup — checklist na gorze sekcji A + krok 4 (sezonowosc) oznaczony jako OBOWIAZKOWY
