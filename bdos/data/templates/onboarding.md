# BDOS AI — Instrukcja instalacji

Cześć! Ten dokument przeprowadzi Cię krok po kroku przez instalację i konfigurację systemu BDOS AI do zarządzania kampaniami Google Ads.

---

## 1. Skąd wziąć credentials

Żeby BDOS mógł łączyć się z Google Ads, potrzebujesz **3 danych**, które sam pobierzesz z Google. Czwarta (Refresh Token) generuje się automatycznie.

| # | Co | Skąd |
|---|-----|------|
| 1 | Developer Token | Google Ads — Centrum API |
| 2 | Client ID | Google Cloud — Credentials |
| 3 | Client Secret | Google Cloud — Credentials (razem z Client ID) |
| 4 | Refresh Token | Automatycznie — przy instalacji BDOS |

### Developer Token

Developer Token to klucz, który pozwala BDOS komunikować się z Google Ads API.

1. Zaloguj się na konto MCC (Manager Account) w ads.google.com
2. Kliknij **Narzędzia i ustawienia** (ikona klucza) i wybierz **Centrum API**
3. Skopiuj **Developer Token**

> Nie masz konta MCC? Utwórz darmowe na ads.google.com/home/tools/manager-accounts. Nowy Developer Token ma status **Test** — wystarczy do raportów. Do zmian na kontach (budżety, kampanie) potrzebny **Basic Access** — aplikujesz w Centrum API, Google przyznaje go w kilka dni.

### Projekt w Google Cloud

Google Cloud to platforma, w której włączysz dostęp do API. Nie kosztuje.

1. Wejdź na console.cloud.google.com
2. Na samej górze kliknij listę projektów i wybierz **Nowy projekt**
3. Wpisz dowolną nazwę (np. "BDOS") i kliknij **Utwórz**
4. Upewnij się, że nowy projekt jest wybrany na górze strony

### Włącz Google Ads API

1. W menu po lewej kliknij **APIs & Services** i potem **Library**
2. W wyszukiwarce wpisz **Google Ads API**
3. Kliknij wynik i wciśnij **Enable**

### Client ID i Client Secret

1. W menu po lewej: **APIs & Services** i potem **Credentials**
2. Kliknij **Create Credentials** i wybierz **OAuth client ID**
3. Jeśli Google poprosi o skonfigurowanie OAuth consent screen:
   - Typ: **External**
   - Wypełnij tylko wymagane pola (nazwa aplikacji, email)
   - Resztę pomiń i zapisz
   - Wróć do **Credentials** i kliknij **Create Credentials** ponownie
4. Typ aplikacji: **Desktop app** (nazwa dowolna)
5. Kliknij **Create**
6. Pojawi się okno z **Client ID** i **Client Secret** — zapisz oba!

---

## 2. Przygotowanie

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

- **Adres email** z którego zostało dokonane zamówienie BDOS.ai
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

### Pobierz BDOS z GitHub

Otwórz terminal:

- **Windows** — wyszukaj **cmd** w menu Start i kliknij **Wiersz polecenia**
- **Mac** — naciśnij **Cmd + Spacja**, wpisz **Terminal** i naciśnij Enter

Wpisz poniższe komendy (jedna po drugiej, każdą zatwierdź Enterem):

```
git clone https://github.com/liveads-pl/BDOS-AI.git
cd BDOS-AI
```

**Możliwe problemy:**

- **"git is not recognized"** lub **"command not found: git"** — Git nie jest zainstalowany. Na **Windows** wpisz `winget install Git.Git`, na **Macu** wpisz `xcode-select --install`. Po instalacji **zamknij terminal, otwórz nowy** i spróbuj `git clone` ponownie
- **"not found"** lub **"access denied"** — nie masz dostępu do repozytorium. Upewnij się, że zaakceptowałeś zaproszenie z GitHub (punkt 2)
- **Git prosi o login i hasło** — wpisz swój login z GitHub. Jako hasło podaj **Personal Access Token** (nie hasło do GitHub!). Wygenerujesz go na github.com/settings/tokens → **Generate new token (classic)** → zaznacz **repo** → **Generate token**. Skopiuj token i wklej jako hasło (nie zobaczysz go na ekranie — to normalne)

### Uruchom instalator

Instalator automatycznie zainstaluje wszystko co potrzebne: Git, Python, pakiety BDOS, Claude Code. Sprawdzi co już masz i doinstaluje tylko to, czego brakuje.

**Windows** — w tym samym terminalu wpisz:

```
INSTALUJ.bat
```

**Mac** — w tym samym terminalu wpisz:

```
bash INSTALUJ.sh
```

### Co robi instalator krok po kroku

Nie musisz rozumieć każdego kroku — instalator zrobi wszystko sam. Dla orientacji:

1. **Sprawdza Git** — jeśli brak, instaluje automatycznie
2. **Sprawdza Python** — jeśli brak, instaluje automatycznie (na Macu przez Homebrew, na Windows przez winget)
3. **Instaluje pakiety BDOS** — pobiera biblioteki potrzebne do działania systemu
4. **Otwiera plik credentials** — tutaj wklejasz 3 dane z punktu 1 (Developer Token, Client ID, Client Secret). Plik otworzy się w Notatniku (Windows) lub TextEdit (Mac). Zamień tekst `WKLEJ_TUTAJ` na swoje wartości, zapisz plik (Ctrl+S / Cmd+S) i wróć do terminala
5. **Generuje Refresh Token** — otworzy się przeglądarka. Zaloguj się na konto Google powiązane z Google Ads i kliknij "Zezwól". Token zapisze się automatycznie
6. **Instaluje Claude Code** — narzędzie AI, przez które będziesz używać BDOS. **Wymaga płatnej subskrypcji Claude** (Pro lub Max) na claude.ai — jeśli jeszcze nie masz, załóż konto i wykup plan przed instalacją
7. **Uruchamia Claude Code** — po zakończeniu instalator od razu odpala BDOS. Napisz "Dodaj konto" żeby podpiąć swoje konta Google Ads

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

Po zainstalowaniu — za każdym razem gdy chcesz pracować z BDOS, otwierasz terminal i wpisujesz:

```
cd BDOS-AI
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

- **Weryfikuj zmiany przed zatwierdzeniem** — system domyślnie pokazuje co zamierza zrobić i pyta o zgodę, ale Twoją odpowiedzialnością jest sprawdzenie, czy zmiana jest prawidłowa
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
