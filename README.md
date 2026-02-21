# GADS — Zarządzaj Google Ads z Claude Code

System do zarządzania kampaniami Google Ads przez konwersację z AI. Piszesz po polsku, system analizuje konta, diagnozuje problemy i optymalizuje kampanie.

---

## Wymagania

- Konto Google Ads z dostępem do API (developer token)
- Claude Code (instalowany automatycznie przez instalator)

---

## Instalacja — Windows

### 1. Zainstaluj Git

Otwórz **cmd** (wyszukaj "cmd" w menu Start) i wpisz:

```
winget install Git.Git
```

**Po instalacji zamknij terminal i otwórz nowy** — to ważne, żeby Git był dostępny.

> Jeśli `winget` nie działa: wejdź na https://git-scm.com/download/win, pobierz i zainstaluj (domyślne opcje OK).

### 2. Pobierz BIDZ OS

W nowym terminalu:

```
git clone https://github.com/liveads-pl/BIDZ-OS.git
cd BIDZ-OS
```

### 3. Uruchom instalator

Kliknij dwukrotnie plik `INSTALUJ.bat` w katalogu BIDZ-OS.

Instalator automatycznie:
- Sprawdzi/zainstaluje Python 3.12+
- Zainstaluje GADS i zależności (2-3 minuty)
- Przygotuje przestrzeń użytkownika (`my/`)
- Sprawdzi/zainstaluje Claude Code
- Uruchomi Claude Code

### 4. Konfiguracja Google Ads API

Po uruchomieniu Claude Code napisz:

```
Pomóż mi skonfigurować dane do Google Ads API
```

Claude przeprowadzi Cię krok po kroku przez:
- Stworzenie projektu w Google Cloud Console
- Włączenie Google Ads API
- Wygenerowanie OAuth credentials (Client ID + Client Secret)
- Podanie Developer Token
- Autoryzację (otworzy przeglądarkę → zaloguj się → Zezwól)

### 5. Dodaj konto Google Ads

W Claude Code napisz:

```
Dodaj konto
```

Podaj ID konta (10 cyfr, bez myślników) lub ID konta MCC — system pobierze resztę danych automatycznie.

---

## Instalacja — Mac

### 1. Zainstaluj Homebrew (jeśli nie masz)

Otwórz **Terminal** (Applications → Utilities → Terminal) i wpisz:

```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Instalacja może potrwać kilka minut. Terminal poprosi o hasło do Maca — wpisz je i naciśnij Enter (hasło nie będzie widoczne podczas wpisywania, to normalne). W trakcie instalacji mogą być pobierane Xcode Command Line Tools (~1-2 GB) — to może trwać 10-15 minut.

> Jeśli masz już Homebrew — pomiń ten krok. Sprawdź: `brew --version`

### 2. Zainstaluj Git (jeśli nie masz)

```
git --version
```

Jeśli pojawi się okno instalacji Xcode tools — kliknij **Install** i poczekaj. Jeśli masz już Git — pomiń.

### 3. Pobierz BIDZ OS

```
git clone https://github.com/liveads-pl/BIDZ-OS.git
cd BIDZ-OS
```

### 4. Uruchom instalator

```
bash instaluj.sh
```

Instalator automatycznie:
- Sprawdzi/zainstaluje Python 3.12+ (przez Homebrew)
- Zainstaluje GADS i zależności (2-3 minuty)
- Przygotuje przestrzeń użytkownika (`my/`)

### 5. Zainstaluj Claude Code

```
npm install -g @anthropic-ai/claude-code
```

> Jeśli nie masz npm: `brew install node`

### 6. Uruchom Claude Code

```
cd BIDZ-OS
claude
```

### 7. Konfiguracja Google Ads API

Po uruchomieniu Claude Code napisz:

```
Pomóż mi skonfigurować dane do Google Ads API
```

Claude przeprowadzi Cię krok po kroku (identycznie jak na Windows — patrz krok 4 wyżej).

### 8. Dodaj konto Google Ads

W Claude Code napisz:

```
Dodaj konto
```

---

## Użycie

W Claude Code piszesz po polsku, np.:

```
"Pokaż moje konta"
"Zdiagnozuj konto"
"Jakie frazy marnują budżet?"
"Porównaj wyniki tego tygodnia z poprzednim"
"Podnieś budżet kampanii Brand o 20%"
"Wyklucz frazy: darmowe, torrent"
```

## Reguły diagnostyczne

Każde konto ma własne reguły (inne progi dla ecommerce, inne dla lead-gen).

```
"Pokaż reguły konta"
"Zmień próg CPA na 200 PLN"
```

## Google Sheets (opcjonalne)

Eksport danych do arkuszy Google. Wymaga włączenia Google Sheets API w Google Cloud Console.

W Claude Code:

```
"Włącz integrację z Google Sheets"
```

Claude pomoże z konfiguracją.

## Aktualizacja

W terminalu, w katalogu BIDZ-OS:

```
gads update
```

Aktualizuje core systemu. Twoje pliki w `my/` nigdy nie są nadpisywane.

## Twoja przestrzeń (`my/`)

Pliki, które nigdy nie są nadpisywane przez aktualizacje:

| Katalog | Co tam wrzucać |
|---------|---------------|
| `my/knowledge/` | Twoja wiedza (.md) — zasady, preferencje |
| `my/skills/` | Twoje skille (auto-wywoływane przez Claude) |
| `my/commands/` | Twoje komendy (ręczne) |
| `my/CLAUDE.md` | Dodatkowe instrukcje dla Claude |

Po dodaniu plików uruchom `gads update --regenerate` żeby Claude je widział.

## Bezpieczeństwo

- Dane uwierzytelniające (Client ID, Secret, Refresh Token) są zapisane **lokalnie** w `~/.gads/credentials.yaml` — **nigdy nie udostępniaj tego pliku nikomu**
- Refresh token daje dostęp do Twoich kont Google Ads — traktuj go jak hasło
- Plik `credentials.yaml` ma ograniczone uprawnienia (tylko Twój użytkownik może go czytać)
- System nie wysyła żadnych danych na zewnętrzne serwery — działa w 100% lokalnie
- Jeśli podejrzewasz wyciek — unieważnij token: https://myaccount.google.com/permissions
