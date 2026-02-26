# BDOS AI by Krzysztof Bycina & Karol Dziedzic

## Zarządzaj Google Ads z Claude Code

System do zarządzania kampaniami Google Ads przez konwersację z AI. Piszesz po polsku, system analizuje konta, diagnozuje problemy i optymalizuje kampanie.

> **Nie pobieraj jako ZIP.** Użyj `git clone` — tylko wtedy działa aktualizacja (`bdos update`).

---

## Instalacja

### 1. Zainstaluj Git

**Windows** — otwórz **cmd** (wyszukaj "cmd" w menu Start):

```
winget install Git.Git
```

> Jeśli `winget` nie działa: pobierz z https://git-scm.com/downloads/win (domyślne opcje OK).

**Mac** — otwórz **Terminal** (Cmd + Space → "Terminal"):

```
xcode-select --install
```

Po instalacji **zamknij terminal i otwórz nowy**.

### 2. Zainstaluj Claude Code

**Mac / Linux:**

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

**Windows (PowerShell):**

```powershell
irm https://claude.ai/install.ps1 | iex
```

> Windows (CMD): `curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd`

Po instalacji **zamknij terminal i otwórz nowy**.

### 3. Pobierz i uruchom BDOS

```
git clone https://github.com/liveads-pl/BDOS-AI.git
cd BDOS-AI
claude
```

W Claude Code napisz:

```
Zainstaluj BDOS
```

System interaktywnie przeprowadzi Cię przez resztę: instalacja Pythona, pakietów, credentials i autoryzacja OAuth. Jeśli coś nie zadziała — Claude od razu to zdiagnozuje i naprawi.

---

<details>
<summary><strong>Alternatywa: instalacja przez skrypt (bez Claude Code)</strong></summary>

Jeśli z jakiegoś powodu nie możesz użyć Claude Code do instalacji, w katalogu BDOS-AI uruchom skrypt:

- **Windows:** kliknij dwukrotnie `INSTALUJ.bat`
- **Mac:** `./instaluj.sh`

Skrypt automatycznie zainstaluje Python, zależności, przygotuje przestrzeń użytkownika i uruchomi Claude Code.

</details>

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
