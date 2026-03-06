---
description: Instalacja BDOS — przeprowadź użytkownika przez konfigurację systemu
---

Instalacja BDOS dla użytkowników którzy mają Git i Claude Code.
Użytkownik zrobił `git clone` i odpalił `claude` w katalogu projektu.

**ZASADY:**
- **Bądź proaktywny** — URUCHAMIAJ komendy, nie pokazuj ich użytkownikowi do ręcznego wpisywania.
- **NIGDY nie pytaj o credentials** (client_id, client_secret, developer_token, refresh_token). Wskaż plik do edycji — użytkownik uzupełnia sam.

## Krok 1 — Sprawdź i zainstaluj Pythona

URUCHOM:
```bash
python3 --version 2>/dev/null || python --version 2>/dev/null
```

Wymagany Python 3.12+. Trzy scenariusze:

### A) Python działa i wersja 3.12+ → przejdź do Kroku 2

### B) Brak Pythona lub exit code 49 (Windows Store stub) → zainstaluj

**Mac** — URUCHOM:
```bash
brew install python
```

**Windows** — URUCHOM:
```bash
winget install Python.Python.3.12 --accept-package-agreements --accept-source-agreements
```

Jeśli `winget` niedostępny → powiedz: pobierz z https://python.org/downloads (zaznaczyć "Add Python to PATH").

Po instalacji przejdź do scenariusza C.

### C) Python zainstalowany ale nie w PATH (exit 49 po restarcie terminala, lub winget mówi "already installed")

Python jest zainstalowany ale terminal go nie widzi. URUCHOM — znajdź go i dodaj do PATH:

**Windows:**
```bash
PY=$(ls /c/Users/*/AppData/Local/Programs/Python/Python3*/python.exe 2>/dev/null | head -1) && echo "Znaleziono: $PY" && $PY --version
```

Jeśli znaleziono — użyj pełnej ścieżki do Pythona we WSZYSTKICH kolejnych komendach (`$PY -m pip install ...` zamiast `python -m pip install ...`).

**Dodaj do PATH na stałe** — URUCHOM:
```bash
PYDIR=$(dirname "$PY") && export PATH="$PYDIR:$PATH" && echo "PATH zaktualizowany: $PYDIR"
```

**WAŻNE**: Jeśli Python nie jest w PATH — NIE każ użytkownikowi restartować terminala po raz kolejny. Znajdź go sam i kontynuuj z pełną ścieżką.

## Krok 2 — Zainstaluj pakiet BDOS

**Mac:**
```bash
python3 -m pip install -e ".[all]" --quiet --disable-pip-version-check --break-system-packages
```

**Windows:**
```bash
python -m pip install -e ".[all]" --quiet --disable-pip-version-check
```

Jeśli `pip install` się nie powiedzie — pokaż pełny output błędu i zaproponuj rozwiązanie.

## Krok 3 — Credentials

Utwórz katalog i skopiuj szablon:

```bash
mkdir -p ~/.bdos && cp bdos/data/templates/credentials.yaml ~/.bdos/credentials.yaml
```

Powiedz użytkownikowi:

> Uzupełnij plik `~/.bdos/credentials.yaml` swoimi danymi:
>
> | Pole | Skąd wziąć |
> |------|------------|
> | `client_id` | Google Cloud Console → Credentials → OAuth 2.0 Client (typ: Desktop app) |
> | `client_secret` | Tam samo — obok client_id |
> | `developer_token` | Google Ads → Narzędzia i ustawienia → Centrum API |
>
> Otwórz plik:
> - **Mac**: `open -t ~/.bdos/credentials.yaml`
> - **Windows**: `notepad %USERPROFILE%\.bdos\credentials.yaml`
>
> Uzupełnij, zapisz i napisz mi "gotowe".

**NIGDY nie czytaj tego pliku. NIGDY nie pytaj o wartości credentials. NIGDY nie wyświetlaj ich w terminalu.**

Poczekaj na potwierdzenie użytkownika.

## Krok 4 — Autoryzacja OAuth

```bash
bdos auth
```

Otworzy przeglądarkę. Użytkownik loguje się na konto Google i klika "Zezwól". Refresh token zapisze się automatycznie.

Jeśli błąd — sprawdź czy credentials.yaml jest poprawnie uzupełniony (bez cudzysłowów wokół wartości itp.).

## Krok 5 — Generuj pliki konfiguracyjne

```bash
bdos update --regenerate
```

To utworzy:
- `my/` — przestrzeń użytkownika (skille, komendy, CLAUDE.md)
- `CLAUDE.md` — instrukcje dla Claude Code
- `.claude/skills/` i `.claude/commands/` — skille i komendy
- `.claude/settings.json` — hooki BDOS

## Krok 6 — Git hooks

Skonfiguruj auto-regenerację po `git pull`:

**Mac:**
```bash
printf '#!/bin/sh\ncd "$(git rev-parse --show-toplevel)" && (python3 -m bdos.updater regenerate 2>/dev/null || python -m bdos.updater regenerate) > /dev/null 2>&1\n' > .git/hooks/post-merge && chmod +x .git/hooks/post-merge
cp .git/hooks/post-merge .git/hooks/post-rewrite && chmod +x .git/hooks/post-rewrite
```

**Windows:**
```bash
printf '#!/bin/sh\ncd "$(git rev-parse --show-toplevel)" && (python3 -m bdos.updater regenerate 2>/dev/null || python -m bdos.updater regenerate) > /dev/null 2>&1\n' > .git/hooks/post-merge
cp .git/hooks/post-merge .git/hooks/post-rewrite
```

## Krok 7 — Gotowe

Powiedz użytkownikowi:

> Instalacja zakończona! Zamknij i otwórz ponownie `claude` żeby załadować nowe skille i hooki.
> Potem napisz "Dodaj konto" żeby podpiąć swoje pierwsze konto Google Ads.

## Ważne

- **NIGDY nie zbieraj sekretów** — credentials, tokeny, hasła. Wskaż plik, użytkownik edytuje sam.
- Wykryj system operacyjny (Mac/Windows) i dostosuj komendy.
- Jeśli cokolwiek się nie powiedzie — pokaż czytelny komunikat, nie surowy traceback.
- Po instalacji użytkownik powinien zamknąć i ponownie otworzyć `claude` żeby nowe hooki i skille się załadowały.
