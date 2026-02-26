# BDOS AI by Krzysztof Bycina & Karol Dziedzic

## Zarządzaj Google Ads z Claude Code

System do zarządzania kampaniami Google Ads przez konwersację z AI. Piszesz po polsku, system analizuje konta, diagnozuje problemy i optymalizuje kampanie.

> **Nie pobieraj jako ZIP.** Użyj `git clone` — tylko wtedy działa aktualizacja (`bdos update`). Szczegóły w sekcji Instalacja.

---

## Wymagania

- **Python 3.12+** (instalator zainstaluje automatycznie, ale jeśli masz starszego — zaktualizuj: https://www.python.org/downloads/)
- Konto Google Ads z dostępem do API (developer token)
- Claude Code (instalowany automatycznie przez instalator)

---

## Szybka instalacja (masz Git i Claude Code)

Jeśli masz już zainstalowane **Git** i **Claude Code** — wystarczą 3 komendy:

```
git clone https://github.com/liveads-pl/BDOS-AI.git
cd BDOS-AI
claude
```

W Claude Code napisz:

```
Zainstaluj BDOS
```

System przeprowadzi Cię przez resztę: instalacja Pythona, pakietów, credentials i autoryzacja OAuth.

> Nie masz Git lub Claude Code? Skorzystaj z pełnego instalatora poniżej — zainstaluje wszystko automatycznie.

---

## Pełna instalacja — Windows

### 1. Zainstaluj Git

Otwórz **cmd** (wyszukaj "cmd" w menu Start) i wpisz:

```
winget install Git.Git
```

**Po instalacji zamknij terminal i otwórz nowy** — to ważne, żeby Git był dostępny.

> Jeśli `winget` nie działa: wejdź na https://git-scm.com/download/win, pobierz i zainstaluj (domyślne opcje OK).

### 2. Pobierz BDOS AI

W nowym terminalu:

```
git clone https://github.com/liveads-pl/BDOS-AI.git
cd BDOS-AI
```

### 3. Uruchom instalator

Kliknij dwukrotnie plik `INSTALUJ.bat` w katalogu BDOS-AI.

Instalator automatycznie:
- Sprawdzi/zainstaluje Python 3.12+
- Zainstaluje BDOS i zależności (2-3 minuty)
- Przygotuje przestrzeń użytkownika (`my/`)
- Sprawdzi/zainstaluje Claude Code
- Uruchomi Claude Code

### 4. Wpisz credentials

Instalator automatycznie otworzy plik `credentials.yaml` w edytorze tekstu. Uzupełnij 3 dane:

1. **Developer Token** — Google Ads → Narzędzia → Centrum API
2. **Client ID + Client Secret** — Google Cloud Console → Credentials → OAuth 2.0 (typ: Desktop app)

Zapisz plik i wróć do instalatora.

> Zamknąłeś plik i nie możesz go znaleźć? W **terminalu** wpisz: `bdos config` — otworzy go ponownie.

> Nie wiesz jak zdobyć te dane? Szczegółowa instrukcja: https://developers.google.com/google-ads/api/docs/first-call/overview

### 5. Wygeneruj refresh token

Otwórz **nowe okno terminala** (cmd lub PowerShell) i wpisz:

```
bdos auth
```

Otworzy się przeglądarka → zaloguj się na konto Google → kliknij **Zezwól** → token zapisze się automatycznie.

### 6. Dodaj konta Google Ads

Teraz uruchom Claude Code (w terminalu, w katalogu BDOS-AI):

```
claude
```

W Claude Code napisz:

```
Dodaj konto
```

Podaj **ID konta MCC** (jeśli zarządzasz wieloma kontami) lub **ID pojedynczego konta** (10 cyfr, bez myślników).

Jeśli podasz MCC, system pokaże listę kont i zapyta, które chcesz dodać. **Wskazówka:** w Google Ads możesz oznaczyć konta etykietą (np. "BDOS") i powiedzieć systemowi, żeby dodał tylko konta z tą etykietą — albo dodaj wszystkie.

System pamięta historię analiz i operacji na każdym koncie. Sugeruje co jeszcze sprawdzić i przypomina o analizach, które dawno nie były robione.

---

## Pełna instalacja — Mac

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

### 3. Pobierz BDOS AI

```
git clone https://github.com/liveads-pl/BDOS-AI.git
cd BDOS-AI
```

### 4. Uruchom instalator

```
./instaluj.sh
```

Instalator automatycznie:
- Sprawdzi/zainstaluje Python 3.12+ (przez Homebrew)
- Zainstaluje BDOS i zależności (2-3 minuty)
- Przygotuje przestrzeń użytkownika (`my/`)

### 5. Wpisz credentials

Instalator automatycznie otworzy plik `credentials.yaml` w edytorze tekstu. Uzupełnij 3 dane:

1. **Developer Token** — Google Ads → Narzędzia → Centrum API
2. **Client ID + Client Secret** — Google Cloud Console → Credentials → OAuth 2.0 (typ: Desktop app)

Zapisz plik i wróć do instalatora.

> Zamknąłeś plik i nie możesz go znaleźć? W **terminalu** wpisz: `bdos config` — otworzy go ponownie.

> Nie wiesz jak zdobyć te dane? Szczegółowa instrukcja: https://developers.google.com/google-ads/api/docs/first-call/overview

### 6. Wygeneruj refresh token

W **terminalu** wpisz:

```
bdos auth
```

Otworzy się przeglądarka → zaloguj się na konto Google → kliknij **Zezwól** → token zapisze się automatycznie.

### 7. Uruchom Claude Code

W **terminalu**, w katalogu BDOS-AI:

```
claude
```

> Jeśli terminal mówi `command not found: claude` — zamknij terminal, otwórz nowy i spróbuj ponownie.

### 8. Dodaj konta Google Ads

W **Claude Code** napisz:

```
Dodaj konto
```

Podaj **ID konta MCC** (jeśli zarządzasz wieloma kontami) lub **ID pojedynczego konta** (10 cyfr, bez myślników).

Jeśli podasz MCC, system pokaże listę kont i zapyta, które chcesz dodać. **Wskazówka:** w Google Ads możesz oznaczyć konta etykietą (np. "BDOS") i powiedzieć systemowi, żeby dodał tylko konta z tą etykietą — albo dodaj wszystkie.

System pamięta historię analiz i operacji na każdym koncie. Sugeruje co jeszcze sprawdzić i przypomina o analizach, które dawno nie były robione.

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

W **terminalu**, w katalogu BDOS-AI:

```
bdos update
```

Aktualizuje core systemu. Twoje pliki w `my/` nigdy nie są nadpisywane.

### Chcę mieć własne repozytorium na GitHubie

Jeśli chcesz przechowywać swoją kopię projektu (np. backup konfiguracji), dodaj swoje repo jako osobny remote:

```
git remote add moje https://github.com/TWOJ-LOGIN/BDOS-AI.git
git push moje master
```

Aktualizacje dalej pobierasz z `origin` (nasze repo) przez `bdos update`. Swoje zmiany pushuj na `moje`.

> Klonujesz na nową maszynę ze swojego repo? Odpal instalator (`INSTALUJ.bat` / `instaluj.sh`) — przygotuje środowisko i wygeneruje pliki konfiguracyjne.

### Nie potrzebuję swojego repo

Nie musisz nic robić. Twoje dane (credentials, konta) są poza projektem w `~/.bdos/` — bezpieczne. Twoje ustawienia w `my/` — aktualizacje ich nie ruszają. Wystarczy `bdos update` gdy chcesz najnowszą wersję.

## Twoja przestrzeń (`my/`)

Pliki, które nigdy nie są nadpisywane przez aktualizacje:

| Katalog | Co tam wrzucać |
|---------|---------------|
| `my/skills/` | Twoje skille (auto-wywoływane przez Claude) |
| `my/commands/` | Twoje komendy (ręczne) |
| `my/CLAUDE.md` | Dodatkowe instrukcje dla Claude |

Po dodaniu plików uruchom w **terminalu**: `bdos update --regenerate` — żeby Claude je widział.

## Etykiety zmian

Każda kampania utworzona lub zmodyfikowana przez BDOS jest automatycznie oznaczana etykietą **`BDOS:DD.MM`** (np. `BDOS:22.02`).

Dzięki temu zawsze możesz:
- W Google Ads przefiltrować elementy po etykiecie `BDOS:*` i zobaczyć co zostało zmienione
- Sprawdzić datę zmiany (dzień i miesiąc w etykiecie)
- W Claude Code napisać `"Pokaż zmiany BDOS z 22.02"` — system znajdzie wszystkie elementy z tą etykietą

> Jeśli nie chcesz etykiet na danym koncie, powiedz Claude: *"Wyłącz etykiety na tym koncie"*.

## Odpowiedzialność

BDOS AI to narzędzie wspomagające zarządzanie kampaniami Google Ads.
Wszelkie zmiany na kontach (budżety, stawki, wykluczenia, reklamy,
słowa kluczowe, ustawienia oraz wszystkie inne elementy) wymagają
potwierdzenia użytkownika. Autor nie ponosi odpowiedzialności za
decyzje podjęte na podstawie danych i sugestii systemu.

## Bezpieczeństwo

Plik `~/.bdos/credentials.yaml` zawiera **poufne dane dostępowe** do Twoich kont Google Ads.

Credentials (Client ID, Secret, Refresh Token) są zapisane **tylko na Twoim komputerze** i nigdy nie są wysyłane nigdzie.

**Twoja odpowiedzialność:**
- Nie udostępniaj pliku `credentials.yaml` nikomu
- Nie wklejaj jego zawartości w chat, email ani żaden formularz online
- Nie kopiuj go na dyski współdzielone ani niezabezpieczone nośniki
- Dbaj o bezpieczeństwo komputera, na którym pracujesz — to Ty odpowiadasz za dane na swoim urządzeniu

Plik jest automatycznie chroniony uprawnieniami systemowymi (tylko Twój użytkownik może go czytać) i wykluczony z Git (.gitignore).

Instalując i używając BDOS AI, akceptujesz pełną odpowiedzialność za bezpieczeństwo pliku `credentials.yaml` oraz danych na swoim komputerze.

---

## Jak pracować z BDOS AI

BDOS AI wykorzystuje Claude Code w połączeniu z Google Ads API, co daje możliwość analizy danych oraz wprowadzania zmian na skalę, która często nie jest osiągalna dla człowieka — lub zajęłaby wielokrotnie więcej czasu.

W zdecydowanej większości przypadków system radzi sobie tak dobrze jak wysokiej klasy specjalista Google Ads. Opiera się na kontekście rozmowy, instrukcjach i wbudowanej wiedzy eksperckiej.

**Jednak — podobnie jak człowiek — może pominąć instrukcję, zapomnieć kontekst rozmowy lub zaproponować zmianę, która nie jest optymalna.** Dlatego:

> **Obowiązkiem użytkownika jest weryfikacja wszystkich zmian wprowadzanych na kontach Google Ads.**

Traktuj BDOS AI jak bardzo zdolnego asystenta, a nie autonomiczny system — każda zmiana budżetu, stawki, wykluczenia czy struktury kampanii powinna być świadomie zatwierdzona przez człowieka.

**Autorzy projektu nie ponoszą odpowiedzialności za zmiany, sugestie ani decyzje podejmowane na podstawie danych i rekomendacji generowanych przez aplikację, Claude Code oraz inne komponenty systemu. Uruchamiając program, akceptujesz te zasady.**
