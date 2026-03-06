---
description: Instalacja BDOS — przeprowadź użytkownika przez konfigurację systemu
---

Instalacja BDOS dla użytkowników którzy mają Git i Claude Code.
Użytkownik zrobił `git clone` i odpalił `claude` w katalogu projektu.

**ZASADY:**
- **Bądź proaktywny** — URUCHAMIAJ komendy, nie pokazuj ich użytkownikowi do ręcznego wpisywania.
- **NIGDY nie pytaj o credentials** (client_id, client_secret, developer_token, refresh_token). Wskaż plik do edycji — użytkownik uzupełnia sam.

## Krok 1 — Sprawdź i zainstaluj Pythona

URUCHOM jedną komendę — sprawdza PATH i standardową lokalizację Windows:
```bash
python3 --version 2>/dev/null || python --version 2>/dev/null || { PY=$(ls /c/Users/*/AppData/Local/Programs/Python/Python3*/python.exe 2>/dev/null | head -1) && echo "Znaleziono poza PATH: $PY" && $PY --version; }
```

Wymagany Python 3.12+. Trzy scenariusze:

### A) Python działa (z PATH lub znaleziony w AppData) i wersja 3.12+

Jeśli wyświetliło "Znaleziono poza PATH" — przejdź do scenariusza C żeby dodać do PATH na stałe, potem Krok 2.
Jeśli `python`/`python3` zadziałało normalnie — przejdź do Kroku 2.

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

Python jest zainstalowany ale terminal go nie widzi. Znajdź go i dodaj do PATH.

**⚠️ URUCHOM DOKŁADNIE TĘ KOMENDĘ — nie zmieniaj, nie zgaduj ścieżek, nie wstawiaj nazwy użytkownika. Glob `*` sam znajdzie właściwy katalog:**

```bash
PY=$(ls /c/Users/*/AppData/Local/Programs/Python/Python3*/python.exe 2>/dev/null | head -1) && echo "Znaleziono: $PY" && $PY --version
```

Jeśli znaleziono — dodaj do PATH **na stałe** (bieżąca sesja + Windows). URUCHOM obie komendy:

```bash
PYDIR=$(dirname "$PY") && SCRIPTS="$PYDIR/Scripts" && export PATH="$PYDIR:$SCRIPTS:$PATH" && echo "PATH bieżąca sesja: $PYDIR"
```

```bash
WINDIR=$(cygpath -w "$PYDIR") && powershell -Command "[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path','User') + ';$WINDIR;$WINDIR\\Scripts', 'User')" && echo "PATH dodany na stałe w Windows: $WINDIR"
```

Po tym `python --version` powinno działać — i w tej sesji, i po restarcie terminala. Przejdź do Kroku 2.

Jeśli glob nic nie znalazł — szukaj szerzej:

```bash
find /c/Users -maxdepth 6 -name "python.exe" -path "*/Python3*" 2>/dev/null | head -3
```

**WAŻNE**: NIE zgaduj ścieżek. NIE wstawiaj nazwy użytkownika ręcznie. NIE każ restartować terminala. Użyj globu `*` lub `find` — niech system sam znajdzie Pythona.

## Krok 2 — Zainstaluj pakiet BDOS

**Mac:**
```bash
python3 -m pip install -e ".[all]" --quiet --disable-pip-version-check --break-system-packages
```

**Windows:**
```bash
python -m pip install -e ".[all]" --quiet --disable-pip-version-check
```

**Jeśli w Kroku 1 Python był znaleziony przez glob (scenariusz C)** — użyj `$PY` zamiast `python`:
```bash
$PY -m pip install -e ".[all]" --quiet --disable-pip-version-check
```

Jeśli `pip install` się nie powiedzie — pokaż pełny output błędu i zaproponuj rozwiązanie.

## Krok 2.5 — Zabezpiecz credentials (PRZED Krokiem 3)

Utwórz blokadę odczytu credentials ZANIM użytkownik wpisze dane:

```bash
mkdir -p .claude && cat > .claude/settings.local.json << 'ENDJSON'
{
  "permissions": {
    "deny": [
      "Read(~/.bdos/credentials.yaml)"
    ]
  }
}
ENDJSON
echo "Blokada credentials aktywna"
```

**Uwaga:** Reguła `Read` blokuje narzędzie Read. Komendy `cp` i `mkdir` NIE są blokowane — potrzebujemy ich w Kroku 3.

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

**⛔ BEZWZGLĘDNY ZAKAZ — credentials.yaml:**
- **NIGDY nie czytaj** tego pliku (Read, cat, python open, yaml.safe_load — ŻADNĄ metodą)
- **NIGDY nie waliduj** zawartości (nie sprawdzaj czy pola są uzupełnione)
- **NIGDY nie pytaj** o wartości credentials
- **NIGDY nie wyświetlaj** ich w terminalu
- Jeśli użytkownik mówi "gotowe" — **wierz mu na słowo** i przejdź do Kroku 4

Poczekaj na potwierdzenie użytkownika.

## Krok 4 — Autoryzacja OAuth

```bash
bdos auth || python -m bdos.cli auth
```

Jeśli `bdos` nie jest w PATH (błąd "command not found") — użyj `python -m bdos.cli auth` (lub `$PY -m bdos.cli auth` jeśli scenariusz C).

Otworzy przeglądarkę. Użytkownik loguje się na konto Google i klika "Zezwól". Refresh token zapisze się automatycznie.

Jeśli błąd — sprawdź czy credentials.yaml jest poprawnie uzupełniony (bez cudzysłowów wokół wartości itp.).

## Krok 5 — Generuj pliki konfiguracyjne

```bash
bdos update --regenerate || python -m bdos.cli update --regenerate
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
