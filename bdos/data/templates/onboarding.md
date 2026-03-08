# BDOS AI — Instrukcja instalacji

Cześć! Ten dokument przeprowadzi Cię krok po kroku przez instalację i konfigurację systemu BDOS AI do zarządzania kampaniami Google Ads.

---

### Potrzebujesz pomocy?

Jeśli na którymkolwiek etapie pojawi się problem — wklej tę instrukcję (PDF) do Claude wraz z informacją, na którym kroku utknąłeś, i dołącz screenshot błędu. Claude przeanalizuje Twoją konkretną sytuację i pomoże ją rozwiązać.

W razie czego napisz na kanale **#support** na Discordzie.

> **Bezpieczeństwo:** Nigdy nie wklejaj swoich credentials (Client ID, Client Secret, Developer Token, Refresh Token) do okna Claude AI ani Claude Code. Credentials uzupełniasz wyłącznie ręcznie w pliku `credentials.yaml` — instalator otworzy go w edytorze tekstu.

---

## 1. Skąd wziąć credentials

Żeby BDOS mógł łączyć się z Google Ads, potrzebujesz **3 danych** (credentials), które sam pobierzesz z Google. Czwarta (Refresh Token) generuje się automatycznie.

| # | Co | Skąd |
|---|-----|------|
| 1 | Developer Token | Google Ads — Centrum API |
| 2 | Client ID | Google Cloud — Credentials |
| 3 | Client Secret | Google Cloud — Credentials (razem z Client ID) |
| 4 | Refresh Token | Automatycznie — przy instalacji BDOS |

### Developer Token

Developer Token to klucz, który pozwala BDOS komunikować się z Google Ads API.

1. Zaloguj się na konto MCK (Moje Centrum Klienta / Manager Account) w ads.google.com
2. Kliknij **Narzędzia i ustawienia** (ikona klucza) i wybierz **Centrum API**
3. Skopiuj **Developer Token**

> Nie masz konta MCK? Utwórz darmowe na ads.google.com/home/tools/manager-accounts. Nowy Developer Token ma status **Test** — wystarczy do raportów. Do zmian na kontach (budżety, kampanie) potrzebny **Basic Access** — aplikujesz w Centrum API, Google przyznaje go w kilka dni.

### Projekt w Google Cloud

Google Cloud to platforma, w której włączysz dostęp do API. Nie kosztuje.

1. Wejdź na console.cloud.google.com
2. Na samej górze kliknij listę projektów i wybierz **Nowy projekt** (New project)
3. Wpisz dowolną nazwę (np. "BDOS") i kliknij **Utwórz** (Create)
4. Upewnij się, że nowy projekt jest wybrany na górze strony

### Włącz Google Ads API

1. W menu po lewej kliknij **Interfejs API i usługi** (APIs & Services) i potem **Biblioteka** (Library)
2. W wyszukiwarce wpisz **Google Ads API**
3. Kliknij wynik i wciśnij **Włącz** (Enable)

### Skonfiguruj Google Auth Platform

Zanim utworzysz Client ID, Google wymaga skonfigurowania aplikacji. To jednorazowy krok.

1. W menu po lewej: **Interfejs API i usługi** (APIs & Services) → **Ekran zgody OAuth** (OAuth consent screen)
2. Zobaczysz ekran **Google Auth Platform** — kliknij **Rozpocznij** (Get Started)
3. Krok 1 — **Informacje o aplikacji** (App Information):
   - **Nazwa aplikacji** (App name): BDOS
   - **Adres e-mail pomocy** (User support email): wybierz swój email
4. Krok 2 — **Odbiorcy** (Audience): wybierz **Zewnętrzny** (External)
5. Krok 3 — **Dane kontaktowe** (Contact Information): wpisz swój email
6. Krok 4 — **Zakończ** (Finish): zaznacz zgodę na warunki i kliknij **Kontynuuj** (Continue)

### Opublikuj aplikację

Ten krok jest ważny — bez niego autoryzacja Google może nie zadziałać.

1. Po zakończeniu konfiguracji trafisz na ekran **Przegląd OAuth** (OAuth overview). W menu po lewej kliknij **Odbiorcy** (Audience)
2. Znajdź sekcję **Stan publikacji** (Publishing status) i kliknij **Opublikuj aplikację** (Publish app)
3. Potwierdź

> Nie przejmuj się — to nie publikuje niczego w internecie. To tylko informuje Google, że aplikacja jest gotowa do użycia. Bez tego Google blokuje logowanie.

### Client ID i Client Secret

1. W menu po lewej kliknij **Klienci** (Clients)
2. Kliknij **+ Utwórz klienta** (+ Create client)
3. Typ aplikacji (Application type): **Aplikacja komputerowa** (Desktop app) — nazwa dowolna
4. Kliknij **Utwórz** (Create)
5. Pojawi się okno z **Client ID** i **Client Secret** — zapisz oba!

---

## 2. Przygotowanie

### Załóż konto Claude (Anthropic)

BDOS działa przez Claude Code — narzędzie AI od Anthropic. Wymaga płatnej subskrypcji.

1. Wejdź na **claude.ai** i załóż konto
2. Wykup plan **Pro** — bez subskrypcji BDOS nie zadziała
3. Zapamiętaj login i hasło — przyda się przy instalacji

### Załóż konto na GitHub

GitHub to serwis, z którego BDOS pobiera aktualizacje. Potrzebujesz darmowego konta.

1. Wejdź na **github.com** i kliknij **Sign up**
2. Podaj swój email, utwórz hasło i wybierz nazwę użytkownika (login)
3. Potwierdź email — kliknij link w wiadomości od GitHub
4. Gotowe — zapamiętaj swój login. Znajdziesz go po kliknięciu **ikony użytkownika** (awatara) w prawym górnym rogu. W rozwijanym menu Twój login wyświetla się tuż obok ikony (np. **andrzejkowalski**)

### Wypełnij formularz rejestracyjny

Po założeniu konta na GitHub wypełnij krótki formularz, żebyśmy mogli nadać Ci dostęp:

**https://docs.google.com/forms/d/e/1FAIpQLSd2IVtsq220lAhS0tVA_cT2LBeF-5CwEt6T_Xcr088h5XBztQ/viewform**

W formularzu podajesz:

- **Adres email,** z którego zostało dokonane zamówienie BDOS.ai
- **Login z GitHub** (widoczny na profilu) — np. wpisz `andrzejkowalski` jeśli Twój link to `github.com/andrzejkowalski`

### Zaakceptuj zaproszenie do repozytorium

Po zakupie BDOS automatycznie otrzymasz zaproszenie do repozytorium na adres email podany przy zamówieniu.

1. Sprawdź skrzynkę email — szukaj wiadomości od **GitHub** z tematem o zaproszeniu do repozytorium
2. Kliknij **Accept invitation** w mailu (lub wejdź na **github.com/notifications** i zaakceptuj tam)
3. Po zaakceptowaniu masz dostęp do repozytorium — możesz przejść do instalacji

---

## 3. Instalacja BDOS

### Zanim zaczniesz — przygotuj credentials

Instalator w pewnym momencie poprosi Cię o wklejenie 3 danych z punktu 1 (Developer Token, Client ID, Client Secret). **Przygotuj je wcześniej** — otwórz Google Ads i Google Cloud Console w przeglądarce, żebyś miał je pod ręką. Dzięki temu instalacja przejdzie gładko, bez przerywania.

Jeśli nie masz jeszcze tych danych — wróć do punktu 1 i przejdź go krok po kroku. Zajmie to 5-10 minut.

Poniżej znajdziesz osobne instrukcje dla Windows i Maca. **Przejdź do swojej sekcji — drugą możesz pominąć.**

---

## 3a. Instalacja — Windows

Otwórz terminal: wyszukaj **cmd** w menu Start i kliknij **Wiersz polecenia**.

**Krok 1: Zainstaluj Git**

Wklej w terminal i zatwierdź Enterem:

```
winget install Git.Git --source winget
```

Po instalacji **zamknij terminal i otwórz nowy** (żeby Git był dostępny).

**Krok 2: Zaloguj się do GitHub**

W nowym terminalu wklej (każdą komendę osobno, zatwierdź Enterem):

```
winget install GitHub.cli --source winget
```

Po instalacji wklej:

```
gh auth login
```

Po wpisaniu `gh auth login` pojawią się pytania (odpowiadaj strzałkami i Enterem):

1. **Where do you use GitHub?** → wybierz **GitHub.com**
2. **Preferred protocol?** → wybierz **HTTPS**
3. **Authenticate Git with your GitHub credentials?** → wybierz **Yes**
4. **How would you like to authenticate?** → wybierz **Login with a web browser**
5. Skopiuj wyświetlony kod, naciśnij Enter — otworzy się przeglądarka
6. Wklej kod w przeglądarce i zatwierdź dostęp

**Krok 3: Pobierz i zainstaluj BDOS**

Wklej w terminal (każdą komendę osobno, zatwierdź Enterem):

```
git clone https://github.com/liveads-pl/BDOS-AI.git
```

```
cd BDOS-AI
```

```
INSTALUJ.bat
```

Instalator zainstaluje Python, pakiety BDOS i Claude Code. **Trwa 5-15 minut** — nie zamykaj terminala.

Jeśli `git clone` nie działa:
- **"not found"** lub **"access denied"** — upewnij się, że zaakceptowałeś zaproszenie z GitHub (punkt 2)

**Po zakończeniu instalatora przejdź do punktu 4 ("Jak zacząć pracę").**

---

## 3b. Instalacja — Mac

Otwórz terminal: naciśnij **Cmd + Spacja**, wpisz **Terminal** i naciśnij Enter.

**Krok 1: Zainstaluj Homebrew**

Homebrew to menedżer pakietów na Maca — potrzebny do instalacji BDOS. Wklej w terminal:

```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Terminal poprosi o hasło do Maca — wpisz je (nie będzie widoczne) i naciśnij Enter. Instalacja trwa 2-5 minut.

Po instalacji wklej te dwie komendy — aktywują Homebrew w terminalu (wystarczy zrobić to raz):

```
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
```

```
eval "$(/opt/homebrew/bin/brew shellenv)"
```

**Krok 2: Zainstaluj Git**

Wklej w terminal:

```
xcode-select --install
```

Pojawi się okno systemowe — kliknij **Zainstaluj** (Install). **Trwa ok. 6 minut** — na świeżym Macu nawet 15+ minut. Poczekaj aż się zakończy.

**Krok 3: Zaloguj się do GitHub**

Wklej w terminal (każdą komendę osobno, zatwierdź Enterem):

```
curl -sS https://webi.sh/gh | sh
```

Po zakończeniu **zamknij terminal i otwórz nowy** (żeby komenda `gh` była dostępna).

W nowym terminalu wklej:

```
gh auth login
```

Po wpisaniu `gh auth login` pojawią się pytania (odpowiadaj strzałkami i Enterem):

1. **Where do you use GitHub?** → wybierz **GitHub.com**
2. **Preferred protocol?** → wybierz **HTTPS**
3. **Authenticate Git with your GitHub credentials?** → wybierz **Yes**
4. **How would you like to authenticate?** → wybierz **Login with a web browser**
5. Skopiuj wyświetlony kod, naciśnij Enter — otworzy się przeglądarka
6. Wklej kod w przeglądarce i zatwierdź dostęp

**Krok 4: Pobierz i zainstaluj BDOS**

Wklej w terminal (każdą komendę osobno, zatwierdź Enterem):

```
git clone https://github.com/liveads-pl/BDOS-AI.git
```

```
cd BDOS-AI
```

```
bash INSTALUJ.sh
```

Instalator zainstaluje Python, pakiety BDOS i Claude Code. **Trwa 5-15 minut** — nie zamykaj terminala.

Jeśli `git clone` nie działa — upewnij się, że zaakceptowałeś zaproszenie z GitHub (punkt 2).

**Po zakończeniu instalatora przejdź do punktu 4 ("Jak zacząć pracę").**

---

### Co robi instalator krok po kroku (Windows i Mac)

Nie musisz rozumieć każdego kroku — instalator zrobi wszystko sam. Dla orientacji:

1. **Sprawdza Git** — jeśli brak, instaluje automatycznie
2. **Sprawdza Python** — jeśli brak, instaluje automatycznie (na Macu przez Homebrew, na Windows przez winget)
3. **Instaluje pakiety BDOS** — pobiera biblioteki potrzebne do działania systemu
4. **Otwiera plik credentials** — tutaj wklejasz 3 dane z punktu 1 (Developer Token, Client ID, Client Secret). Plik otworzy się w Notatniku (Windows) lub TextEdit (Mac). Zamień tekst `WKLEJ_TUTAJ` na swoje wartości, zapisz plik (Ctrl+S / Cmd+S) i wróć do terminala
5. **Generuje Refresh Token** — otworzy się przeglądarka. Zaloguj się na konto Google powiązane z Google Ads. **Zobaczysz ostrzeżenie "Ta aplikacja nie została zweryfikowana przez Google"** — to normalne i bezpieczne (autoryzujesz swoją własną aplikację). Kliknij **Zaawansowane** (Advanced) → **Otwórz BDOS (niebezpieczne)** (Open BDOS (unsafe)), a następnie kliknij **Zezwól** (Allow). Token zapisze się automatycznie
6. **Instaluje Claude Code** — narzędzie AI, przez które będziesz używać BDOS. Wymaga konta Claude z planem Pro (patrz punkt 2)
7. **Uruchamia Claude Code** — po zakończeniu instalator od razu odpala Claude Code. Przy pierwszym uruchomieniu zobaczysz kilka ekranów konfiguracyjnych:
   - **Wybór motywu** (theme) — wybierz jaki Ci się podoba
   - **Autoryzacja** — zaloguj się kontem Claude (Pro)
   - **Ostrzeżenie, że Claude może popełniać błędy** — potwierdź
   - **Czy ufasz temu folderowi?** — potwierdź (to folder BDOS, jest bezpieczny)
   - Po przejściu tych kroków napisz **"Dodaj konto"** żeby podpiąć swoje konta Google Ads

> **UWAGA:** Cała instalacja może potrwać 5-15 minut (w zależności od szybkości internetu). **Nie zamykaj okna terminala** w trakcie — instalator działa w tle.

### Nie zdążyłeś wypełnić credentials podczas instalacji?

Nic się nie stało. Plik credentials czeka na Ciebie i możesz go uzupełnić w dowolnym momencie.

**Gdzie jest plik:**

- **Windows:** `C:\Users\TWOJA_NAZWA\.bdos\credentials.yaml`
- **Mac:** `~/.bdos/credentials.yaml` (katalog domowy, ukryty folder `.bdos`)

**Jak go otworzyć:**

- **Windows:** otwórz Eksplorator plików, w pasku adresu wpisz `%USERPROFILE%\.bdos` i naciśnij Enter. Kliknij prawym na `credentials.yaml` → Otwórz za pomocą → Notatnik
- **Mac:** otwórz Terminal i wpisz `open -t ~/.bdos/credentials.yaml`

**Co wpisać:** zamień tekst `WKLEJ_TUTAJ` na swoje dane (bez cudzysłowów):

```
client_id: 123456789-abcdef.apps.googleusercontent.com
client_secret: GOCSPX-AbCdEfGh123456
developer_token: Ab1Cd2Ef3Gh4Ij5Kl6
```

Po zapisaniu pliku otwórz terminal, wejdź do katalogu BDOS-AI i wpisz `bdos auth` — otworzy się przeglądarka do autoryzacji Google.

---

## 4. Jak zacząć pracę

Po zainstalowaniu — za każdym razem, gdy chcesz pracować z BDOS, otwierasz terminal i wpisujesz:

```
cd BDOS-AI
```

```
claude
```

To uruchamia Claude Code z BDOS. Piszesz po polsku, a system odpowiada i wykonuje operacje na Twoich kontach Google Ads.

Przykładowe komendy (piszesz po polsku):

- **"Pokaż moje konta"** — lista podpiętych kont Google Ads
- **"Zdiagnozuj konto"** — analiza kondycji kampanii, wyniki, problemy
- **"Jakie frazy marnują budżet?"** — analiza wyszukiwanych haseł
- **"Porównaj wyniki tego tygodnia z poprzednim"** — porównanie okresów
- **"Podnieś budżet kampanii Brand o 20%"** — zmiana budżetu
- **"Wyklucz frazy: darmowe, torrent"** — negatywne słowa kluczowe

---

## 5. Bezpieczeństwo i odpowiedzialność

BDOS AI to narzędzie wspomagające — nie autonomiczny system. Traktuj go jak bardzo zdolnego asystenta.

- **Weryfikuj zmiany przed zatwierdzeniem** — system domyślnie pokazuje, co zamierza zrobić i pyta o zgodę, ale Twoją odpowiedzialnością jest sprawdzenie, czy zmiana jest prawidłowa
- **Chroń plik credentials.yaml** — zawiera Twoje klucze dostępu do Google Ads. Nie udostępniaj go nikomu i nie wklejaj jego zawartości w czaty ani maile
- **Credentials przechowywane są lokalnie** — plik credentials.yaml znajduje się na Twoim komputerze w katalogu ~/.bdos/ i jest chroniony uprawnieniami systemowymi

---

## 6. Aktualizacja

W Claude Code napisz:

```
Zaktualizuj BDOS
```

System pobierze najnowszą wersję i przeregeneruje pliki. Aktualizacja dotyczy tylko plików systemowych — Twoje ustawienia i konfiguracja (katalog my/) pozostają bez zmian.

---

> BDOS AI by Krzysztof Bycina & Karol Dziedzic. Wszelkie zmiany na kontach Google Ads wymagają potwierdzenia użytkownika. Autorzy nie ponoszą odpowiedzialności za decyzje podjęte na podstawie danych i sugestii systemu.
