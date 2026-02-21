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

### 4. Wpisz credentials

Instalator utworzył plik `~/.gads/credentials.yaml` z szablonem do uzupełnienia.

Potrzebujesz 3 dane z Google Cloud Console i Google Ads:

1. **Developer Token** — Google Ads → Narzędzia → Centrum API
2. **Client ID + Client Secret** — Google Cloud Console → Credentials → OAuth 2.0 (typ: Desktop app)

> Nie wiesz jak to zrobić? Szczegółowa instrukcja: https://developers.google.com/google-ads/api/docs/first-call/overview

Otwórz plik w edytorze tekstu, uzupełnij dane i zapisz:

- **Windows**: naciśnij `Win + R`, wpisz `%USERPROFILE%\.gads` i Enter — otwórz `credentials.yaml` w Notatniku
- **Mac**: w Finderze naciśnij `Cmd + Shift + G`, wpisz `~/.gads` i Enter — otwórz `credentials.yaml` w TextEdit

### 5. Wygeneruj refresh token

Otwórz **nowe okno terminala** (cmd lub PowerShell) i wpisz:

```
gads auth
```

Otworzy się przeglądarka → zaloguj się na konto Google → kliknij **Zezwól** → token zapisze się automatycznie.

### 6. Dodaj konto Google Ads

Teraz uruchom Claude Code (w terminalu, w katalogu BIDZ-OS):

```
claude
```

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

### 5. Wpisz credentials

Instalator utworzył plik `~/.gads/credentials.yaml` z szablonem do uzupełnienia.

Potrzebujesz 3 dane z Google Cloud Console i Google Ads:

1. **Developer Token** — Google Ads → Narzędzia → Centrum API
2. **Client ID + Client Secret** — Google Cloud Console → Credentials → OAuth 2.0 (typ: Desktop app)

> Nie wiesz jak to zrobić? Szczegółowa instrukcja: https://developers.google.com/google-ads/api/docs/first-call/overview

Jak znaleźć plik: w Finderze naciśnij `Cmd + Shift + G`, wpisz `~/.gads` i Enter. Otwórz `credentials.yaml` w TextEdit lub VS Code, uzupełnij dane i zapisz.

Albo w **terminalu**:

```
open ~/.gads/credentials.yaml
```

### 6. Wygeneruj refresh token

W **terminalu** wpisz:

```
gads auth
```

Otworzy się przeglądarka → zaloguj się na konto Google → kliknij **Zezwól** → token zapisze się automatycznie.

### 7. Uruchom Claude Code

W **terminalu**, w katalogu BIDZ-OS:

```
claude
```

> Jeśli terminal mówi `command not found: claude` — zamknij terminal, otwórz nowy i spróbuj ponownie.

### 8. Dodaj konto Google Ads

W **Claude Code** napisz:

```
Dodaj konto
```

Podaj ID konta (10 cyfr, bez myślników) lub ID konta MCC — system pobierze resztę danych automatycznie.

---

## Użycie

W **Claude Code** piszesz po polsku, np.:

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

W **terminalu**, w katalogu BIDZ-OS:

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

Po dodaniu plików uruchom w **terminalu**: `gads update --regenerate` — żeby Claude je widział.

## Bezpieczeństwo

Plik `~/.gads/credentials.yaml` zawiera **poufne dane dostępowe** do Twoich kont Google Ads.

Credentials (Client ID, Secret, Refresh Token) są zapisane **tylko na Twoim komputerze** i nigdy nie są wysyłane nigdzie.

**Twoja odpowiedzialność:**
- Nie udostępniaj pliku `credentials.yaml` nikomu
- Nie wklejaj jego zawartości w chat, email ani żaden formularz online
- Nie kopiuj go na dyski współdzielone ani niezabezpieczone nośniki
- Dbaj o bezpieczeństwo komputera, na którym pracujesz — to Ty odpowiadasz za dane na swoim urządzeniu

Plik jest automatycznie chroniony uprawnieniami systemowymi (tylko Twój użytkownik może go czytać) i wykluczony z Git (.gitignore).

Instalując i używając BIDZ OS, akceptujesz pełną odpowiedzialność za bezpieczeństwo pliku `credentials.yaml` oraz danych na swoim komputerze.
