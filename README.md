# GADS — Zarządzaj Google Ads z Claude Code

## Instalacja (raz, 10 minut)

### Krok 1: Zainstaluj Git (jeśli nie masz)

**Windows** — otwórz terminal (cmd lub PowerShell) i wpisz:
```
winget install Git.Git
```
Po instalacji zamknij terminal i otwórz nowy.

**Mac** — Git instaluje się automatycznie przy pierwszym użyciu. Jeśli nie, wpisz: `xcode-select --install`

### Krok 2: Pobierz BIDZ OS

```
git clone https://github.com/liveads-pl/BIDZ-OS.git
cd BIDZ-OS
```

### Krok 3: Przygotuj dane Google Ads API

Potrzebujesz 3 rzeczy z Google Cloud Console:

1. Wejdź na https://console.cloud.google.com
2. Stwórz nowy projekt (przycisk "New Project", nazwa dowolna)
3. Włącz **Google Ads API** (i opcjonalnie **Google Sheets API**):
   - Menu → APIs & Services → Enable APIs
   - Szukaj "Google Ads API" → Enable
4. Stwórz credentials:
   - APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID
   - Typ: **Desktop app**
   - Zapisz **Client ID** i **Client Secret**
5. Developer token:
   - Zaloguj się na https://ads.google.com
   - Tools → API Center → Pobierz developer token

### Krok 3: Uruchom instalator

**Windows:** kliknij dwukrotnie `INSTALUJ.bat`

**Mac/Linux:**
```bash
cd gads-project
chmod +x instaluj.sh
./instaluj.sh
```

### Krok 4: Autoryzacja

W terminalu:
```bash
gads auth
```

Otworzy się przeglądarka → zaloguj się na konto Google → kliknij **Zezwól** → token wróci automatycznie.

Komenda poprosi o Client ID, Client Secret i Developer Token z kroku 2. Refresh token wygeneruje się sam.

### Krok 5: Uruchom Claude Code

Otwórz terminal w katalogu projektu i uruchom `claude`.

## Użycie

W terminalu z Claude Code piszesz po polsku:

```
"Pokaż moje konta"
"Dodaj konto, ID: 1234567890, nazwa: alfa"
"Zdiagnozuj konto alfa"
"Jakie frazy marnują budżet na koncie alfa?"
"Porównaj wyniki tego tygodnia z poprzednim"
"Podnieś budżet kampanii Brand o 20%"
"Wyklucz frazy: darmowe, torrent"
```

## Dodawanie kont

W Claude Code: "Dodaj nowe konto, ID: 2222222222, nazwa: beta"

System pobierze dane konta i zaproponuje reguły diagnostyczne.

## Reguły diagnostyczne

Każde konto ma własne reguły (inne progi dla ecommerce, inne dla lead-gen).
W Claude Code: "Pokaż reguły konta alfa" albo "Zmień próg CPA na koncie alfa na 200 PLN"

## Google Sheets (opcjonalne)

Możesz eksportować dane kampanii do arkuszy Google Sheets. To **opcjonalna** funkcja — jeśli jej nie potrzebujesz, nic nie musisz zmieniać.

### Jak włączyć

1. Wejdź na https://console.cloud.google.com (ten sam projekt co Google Ads)
2. Menu → APIs & Services → Enable APIs → szukaj "Google Sheets API" → **Enable**
3. W terminalu:
   ```bash
   gads auth --add sheets
   ```
   Otworzy się przeglądarka — zaloguj się i kliknij Zezwól. Nowy token z dostępem do Sheets zapisze się automatycznie.

### Użycie

W Claude Code:
```
"Pobierz dane z arkusza 1BxiMVs0XRA5n...FkwEQ z zakresu Arkusz1!A:Z"
"Wrzuć wyniki kampanii do arkusza 1BxiMVs0XRA5n...FkwEQ"
"Dopisz raporty tygodniowe do arkusza"
```
