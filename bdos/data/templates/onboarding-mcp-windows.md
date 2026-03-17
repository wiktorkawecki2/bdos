# Claude Code + Google Ads — Instrukcja instalacji (Windows)

Cześć! Ten dokument przeprowadzi Cię krok po kroku przez instalację i konfigurację Claude Code z dostępem do Google Ads API.

Po zakończeniu będziesz mógł rozmawiać z AI o swoich kampaniach Google Ads — pytać o wyniki, analizować dane i otrzymywać rekomendacje. Wszystko w terminalu, po polsku, jak w czacie.

> To rozwiązanie oparte na open-source'owym projekcie Google — **google-ads-mcp**. Daje dostęp do odczytu danych z kont Google Ads. Jeśli szukasz pełnego systemu do zarządzania kampaniami (tworzenie, edycja, diagnostyka, raporty PDF, strategia) — sprawdź **BDOS AI** na bdos.ai.

---

## Co będziesz potrzebować

| # | Co | Po co |
|---|-----|-------|
| 1 | Konto Claude (plan Pro) | AI, które będzie analizować Twoje kampanie |
| 2 | Developer Token | Klucz do Google Ads API |
| 3 | ID konta MCK | Identyfikator konta Manager (10 cyfr) |
| 4 | Client ID + Client Secret | Autoryzacja aplikacji w Google Cloud |
| 5 | PowerShell na Windowsie | Okno, w którym wpisujesz polecenia |

Cała instalacja zajmuje ok. 20-30 minut. Większość czasu to czekanie na pobieranie pakietów.

---

## 1. Konta i subskrypcje

### Załóż konto Claude (Anthropic)

Claude Code to narzędzie AI od Anthropic, które działa w terminalu. Wymaga płatnej subskrypcji.

1. Wejdź na **claude.ai** i załóż konto
2. Wykup plan **Pro** — bez subskrypcji Claude Code nie zadziała
3. Zapamiętaj login i hasło

---

## 2. Skąd wziąć credentials

Żeby Claude mógł czytać dane z Twoich kont Google Ads, potrzebujesz **3 danych** (credentials), które pobierzesz z Google.

| # | Co | Skąd |
|---|-----|------|
| 1 | Developer Token | Google Ads — Centrum API |
| 2 | Client ID | Google Cloud — Credentials |
| 3 | Client Secret | Google Cloud — Credentials (razem z Client ID) |

### Developer Token

Developer Token to klucz, który pozwala łączyć się z Google Ads API.

1. Zaloguj się na konto MCK (Moje Centrum Klienta / Manager Account) w ads.google.com
2. Kliknij **Narzędzia i ustawienia** (ikona klucza) i wybierz **Centrum API**
3. Skopiuj **Developer Token**

> Nie masz konta MCK? Utwórz darmowe na ads.google.com/home/tools/manager-accounts. Nowy Developer Token ma status **Test** — wystarczy do odczytu danych. Do zmian na kontach potrzebny **Basic Access** — aplikujesz w Centrum API, Google przyznaje go w kilka dni.

### Projekt w Google Cloud

Google Cloud to platforma, w której włączysz dostęp do API. Nie kosztuje.

1. Wejdź na console.cloud.google.com
2. Na samej górze kliknij listę projektów i wybierz **Nowy projekt** (New project)
3. Wpisz dowolną nazwę (np. "Google Ads AI") i kliknij **Utwórz** (Create)
4. Upewnij się, że nowy projekt jest wybrany na górze strony

### Włącz Google Ads API

1. W menu po lewej kliknij **Interfejs API i usługi** (APIs & Services) i potem **Biblioteka** (Library)
2. W wyszukiwarce wpisz **Google Ads API**
3. Kliknij wynik i wciśnij **Włącz** (Enable)

### Skonfiguruj Google Auth Platform

Zanim utworzysz Client ID, Google wymaga skonfigurowania aplikacji. To jednorazowy krok.

1. W menu po lewej: **Interfejs API i usługi** (APIs & Services) → **Ekran zgody OAuth** (OAuth consent screen)
2. Zobaczysz ekran **Google Auth Platform** — kliknij **Rozpocznij** (Get Started)
3. Krok 1 — **Informacje o aplikacji** (App Information): wpisz dowolną nazwę i wybierz swój email jako adres pomocy
4. Krok 2 — **Odbiorcy** (Audience): wybierz **Z zewnątrz** (External)
5. Krok 3 — **Dane kontaktowe** (Contact Information): wpisz swój email
6. Krok 4 — **Zakończ** (Finish): zaznacz zgodę na warunki i kliknij **Kontynuuj** (Continue)

### Opublikuj aplikację

Ten krok jest ważny — bez niego autoryzacja Google może nie zadziałać.

1. Po zakończeniu konfiguracji trafisz na ekran **Przegląd OAuth** (OAuth overview). W menu po lewej kliknij **Odbiorcy** (Audience)
2. Znajdź sekcję **Stan publikacji** (Publishing status) i kliknij **Opublikuj aplikację** (Publish app)
3. Potwierdź

> Nie przejmuj się — to nie publikuje niczego w internecie. To tylko informuje Google, że aplikacja jest gotowa do użycia. Bez tego Google blokuje logowanie.

### Client ID i Client Secret

1. W menu po lewej kliknij **Klienty** (Clients)
2. Kliknij **+ Utwórz klienta** (+ Create client)
3. Typ aplikacji (Application type): **Aplikacja komputerowa** (Desktop app) — nazwa dowolna
4. Kliknij **Utwórz** (Create)
5. Pojawi się okno z **Client ID** i **Client Secret** — zapisz oba!
6. Kliknij **Pobierz JSON** (Download JSON) — zapisz plik, przyda się w kroku 3

Masz już wszystkie dane potrzebne do instalacji — Developer Token, Client ID, Client Secret i plik JSON. Czas zainstalować narzędzia.

---

## 3. Instalacja

Przygotuj wcześniej 3 dane z punktu 2 (Developer Token, Client ID, Client Secret) oraz pobrany plik JSON. Otwórz Google Ads i Google Cloud Console w przeglądarce, żebyś miał je pod ręką.

Otwórz **PowerShell**: naciśnij **Win + X** i wybierz **Terminal** (lub **PowerShell**). Możesz też nacisnąć **Win**, wpisać **PowerShell** i nacisnąć Enter.

> Wszystkie komendy wklejaj w PowerShell. Aby wkleić — kliknij prawym przyciskiem myszy w okno PowerShell.

### Krok 1: Zainstaluj Python

Sprawdź, czy masz już Pythona:

```
python --version
```

Jeśli wyświetli `Python 3.10` lub wyżej — masz, przejdź do kroku 2.

Jeśli nie masz — zainstaluj przez Microsoft Store lub ze strony python.org:

**Opcja A — Microsoft Store** (najprościej):

```
winget install Python.Python.3.12
```

**Opcja B — python.org**:

1. Wejdź na python.org/downloads
2. Pobierz najnowszą wersję (3.12+)
3. Uruchom instalator — **zaznacz "Add Python to PATH"** na pierwszym ekranie!
4. Kliknij "Install Now"

Po instalacji **zamknij PowerShell i otwórz nowy** (żeby ścieżki się odświeżyły).

### Krok 2: Zainstaluj pipx

pipx pozwala uruchamiać narzędzia Pythona w izolacji. Wklej w PowerShell:

```
pip install pipx
```

```
pipx ensurepath
```

Po ostatniej komendzie **zamknij PowerShell i otwórz nowy**.

### Krok 3: Zaloguj się do Google (gcloud)

gcloud CLI pozwala uwierzytelnić się z Google Ads API.

**Zainstaluj gcloud CLI:**

```
winget install Google.CloudSDK
```

Po instalacji **zamknij PowerShell i otwórz nowy**.

Sprawdź, czy działa:

```
gcloud --version
```

**Zaloguj się** — wklej poniższą komendę, podmieniając `SCIEZKA_DO_PLIKU_JSON` na ścieżkę do pliku JSON z punktu 2:

```
gcloud auth application-default login --scopes="https://www.googleapis.com/auth/adwords,https://www.googleapis.com/auth/cloud-platform" --client-id-file=SCIEZKA_DO_PLIKU_JSON
```

> Ścieżkę do pliku możesz uzyskać w prosty sposób: przytrzymaj **Shift**, kliknij prawym przyciskiem myszy na plik JSON i wybierz **Kopiuj jako ścieżkę**. Wklej zamiast `SCIEZKA_DO_PLIKU_JSON`.

Otworzy się przeglądarka — zaloguj się kontem Google i zatwierdź dostęp.

> Może pojawić się komunikat "Ta aplikacja nie została zweryfikowana". To normalne. Kliknij **Zaawansowane**, potem **Otwórz... (niebezpieczne)**, a następnie **Zezwól**.

PowerShell wyświetli ścieżkę do pliku credentials — **zapisz ją**:

```
Credentials saved to file:
C:\Users\TwojaNazwa\AppData\Roaming\gcloud\application_default_credentials.json
```

### Krok 4: Zainstaluj Claude Code

Wklej w PowerShell:

```
irm https://claude.ai/install.ps1 | iex
```

Po instalacji **zamknij PowerShell i otwórz nowy**.

Sprawdź czy działa:

```
claude --version
```

Przy pierwszym uruchomieniu Claude Code poprosi o:
- **Wybór motywu** (theme) — wybierz jaki Ci się podoba
- **Autoryzację** — zaloguj się kontem Claude (Pro)
- **Potwierdzenie** że Claude może popełniać błędy

### Krok 5: Podłącz Google Ads do Claude Code

Jedna komenda łączy Claude z Google Ads API — nie musisz klonować repo ani edytować plików konfiguracyjnych.

Otwórz folder konfiguracji Claude Code — wklej w PowerShell:

```
explorer "%USERPROFILE%\.claude"
```

Otwórz plik **settings.json** w Notatniku (kliknij prawym → Otwórz za pomocą → Notatnik). Jeśli pliku nie ma — utwórz nowy.

Wklej poniższą treść i **podmień 4 wartości** na swoje dane:

```
{
  "mcpServers": {
    "google-ads": {
      "command": "pipx",
      "args": [
        "run", "--spec",
        "git+https://github.com/googleads/google-ads-mcp.git",
        "google-ads-mcp"
      ],
      "env": {
        "GOOGLE_ADS_DEVELOPER_TOKEN": "TOKEN",
        "GOOGLE_ADS_LOGIN_CUSTOMER_ID": "MCK_ID",
        "GOOGLE_APPLICATION_CREDENTIALS": "SCIEZKA",
        "GOOGLE_PROJECT_ID": "PROJECT_ID"
      }
    }
  }
}
```

Gdzie:

- **TOKEN** — Developer Token z punktu 2
- **MCK_ID** — ID konta MCK, 10 cyfr bez myślników (np. 1234567890)
- **SCIEZKA** — ścieżka do credentials z kroku 3 (podwójne ukośniki: `C:\\Users\\Jan\\AppData\\...`)
- **PROJECT_ID** — ID projektu z Google Cloud (góra konsoli)

Zapisz plik (Ctrl+S) i zamknij Notatnik.

---

## 4. Jak zacząć pracę

Za każdym razem, gdy chcesz pracować z Claude + Google Ads, otwórz PowerShell i wklej:

```
claude
```

To wszystko! Nie musisz wchodzić do żadnego katalogu — Claude Code ma podłączony Google Ads MCP globalnie.

Sprawdź czy MCP działa — wpisz w Claude:

```
/mcp
```

Powinieneś zobaczyć `google-ads` na liście. Jeśli tak — wszystko działa!

### Co możesz teraz zrobić

Pisz po polsku jak w czacie. Przykłady:

| Pytanie | Co robi |
|---------|---------|
| "Jakie mam konta Google Ads?" | Lista dostępnych kont |
| "Pokaż kampanie dla konta 123-456-7890" | Kampanie na danym koncie |
| "Ile wydałem w ostatnim miesiącu?" | Podsumowanie wydatków |
| "Które kampanie mają najlepszy ROAS?" | Analiza wyników |

### Ograniczenia

Google Ads MCP to narzędzie **tylko do odczytu** — pozwala pytać o dane, ale **nie pozwala zmieniać** kampanii (budżetów, statusów, słów kluczowych). Odpowiedzi Claude bazują na danych z API — **zawsze weryfikuj** ważne wnioski w panelu Google Ads.

---

## 5. Rozwiązywanie problemów

### Claude nie widzi google-ads po wpisaniu /mcp

Sprawdź czy komenda `claude mcp add` wykonała się poprawnie. Możesz zobaczyć listę dodanych serwerów MCP:

```
claude mcp list
```

Jeśli `google-ads` nie ma na liście — uruchom komendę z kroku 5 ponownie.

### Błąd autoryzacji Google

Upewnij się, że:

1. Google Ads API jest włączone w Google Cloud Console
2. Aplikacja jest opublikowana (punkt 2 — "Opublikuj aplikację")
3. Ścieżka do credentials JSON jest poprawna
4. Zalogowałeś się kontem, które ma dostęp do kont Google Ads

### "Developer token is not approved"

Nowy Developer Token ma status **Test** — pozwala na odczyt danych z kont, do których masz bezpośredni dostęp. Jeśli potrzebujesz dostępu do większej liczby kont, aplikuj o **Basic Access** w Centrum API Google Ads.

### pipx nie działa po instalacji

Zamknij PowerShell i otwórz nowy. Jeśli nadal nie działa:

```
pipx ensurepath
```

I ponownie zamknij/otwórz PowerShell.

### Claude Code nie działa po instalacji

Zamknij PowerShell i otwórz nowy. Jeśli nadal nie działa, uruchom instalator ponownie:

```
irm https://claude.ai/install.ps1 | iex
```

### Błąd "python" nie jest rozpoznawane

Python nie został dodany do PATH. Dwie opcje:

1. Odinstaluj i zainstaluj ponownie — tym razem **zaznacz "Add Python to PATH"**
2. Lub dodaj ręcznie: Ustawienia → System → Informacje → Zaawansowane ustawienia systemu → Zmienne środowiskowe → dodaj ścieżkę do Pythona w PATH

### Chcę usunąć lub zmienić konfigurację Google Ads

Aby usunąć serwer MCP:

```
claude mcp remove google-ads
```

Aby zmienić dane (np. inny Developer Token) — usuń i dodaj ponownie z nowymi wartościami.

---

## 6. Co dalej?

To rozwiązanie daje Ci **odczyt danych** z Google Ads w Claude. Jeśli potrzebujesz więcej:

- **Tworzenie i edycja kampanii** (Search, PMax, Shopping)
- **Automatyczna diagnostyka** problemów na koncie
- **Strategia i optymalizacja** z wiedzą ekspercką
- **Raporty PDF** z analizą wyników
- **Zarządzanie wieloma kontami** z jednego miejsca
- **Keyword research** z Keyword Planner API

Sprawdź **BDOS AI** — pełny system do zarządzania Google Ads przez AI: **bdos.ai**

---

> Instrukcja przygotowana przez zespół BDOS AI. Google Ads MCP to open-source'owy projekt Google (licencja Apache 2.0). Claude Code to produkt Anthropic. Odpowiedzialność za decyzje podjęte na podstawie danych spoczywa na użytkowniku.
