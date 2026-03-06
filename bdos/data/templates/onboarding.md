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

### Zainstaluj Git

**Windows** — otwórz cmd (wyszukaj "cmd" w menu Start):

```
winget install Git.Git
```

**Mac** — otwórz Terminal (Cmd + Space, wpisz "Terminal"):

```
xcode-select --install
```

> Po instalacji zamknij terminal i otwórz nowy.

### Zainstaluj Claude Code

**Mac / Linux:**

```
curl -fsSL https://claude.ai/install.sh | bash
```

**Windows** — otwórz cmd lub PowerShell:

```
curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd
```

> **UWAGA: PO WPISANIU TEJ KOMENDY INSTALATOR POBIERA I INSTALUJE CLAUDE CODE W TLE. PROCES MOŻE POTRWAĆ DO 10 MINUT — NIE ZAMYKAJ OKNA TERMINALA. PO ZAKOŃCZENIU ZAMKNIJ TERMINAL I OTWÓRZ NOWY.**

### Pobierz i uruchom BDOS

Otwórz terminal i wpisz poniższe komendy:

```
git clone https://github.com/liveads-pl/BDOS-AI.git
cd BDOS-AI
claude
```

> Jeśli git clone zwraca błąd "not found" lub "access denied" — upewnij się, że zaakceptowałeś zaproszenie z GitHub (krok wyżej).

W Claude Code napisz:

```
Zainstaluj BDOS
```

System interaktywnie przeprowadzi Cię przez resztę: instalacja Pythona, pakietów, credentials i autoryzacja OAuth. Jeśli coś nie zadziała — Claude od razu to zdiagnozuje i naprawi.

---

## 4. Jak zacząć pracę

Po zainstalowaniu — otwierasz terminal, wchodzisz do katalogu BDOS-AI i piszesz **claude**. To uruchamia Claude Code z BDOS.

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
