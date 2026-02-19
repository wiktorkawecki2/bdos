# GADS — Zarządzaj Google Ads z Claude Code

## Instalacja (raz, 10 minut)

### Krok 1: Zainstaluj Pythona

Jeśli nie masz — pobierz z https://python.org/downloads

**WAŻNE przy instalacji: zaznacz "Add Python to PATH"**

### Krok 2: Przygotuj dane Google Ads API

Potrzebujesz 4 rzeczy. Jeśli już masz konto Google Ads:

1. Wejdź na https://console.cloud.google.com
2. Stwórz nowy projekt (przycisk "New Project", nazwa dowolna)
3. Włącz Google Ads API:
   - Menu → APIs & Services → Enable APIs
   - Szukaj "Google Ads API" → Enable
4. Stwórz credentials:
   - APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID
   - Typ: Desktop app
   - Zapisz **Client ID** i **Client Secret**
5. Developer token:
   - Zaloguj się na https://ads.google.com
   - Tools → API Center → Pobierz developer token
6. Refresh token:
   - Użyj narzędzia Google: https://developers.google.com/google-ads/api/docs/get-started/oauth-desktop-app
   - Albo w Claude Code napisz "Pomóż mi uzyskać refresh token"

### Krok 3: Uruchom instalator

**Windows:** kliknij dwukrotnie `INSTALUJ.bat`

**Mac/Linux:**
```bash
cd gads-project
chmod +x instaluj.sh
./instaluj.sh
```

Instalator:
- Zainstaluje system
- Zapyta o dane z kroku 2

### Krok 4: Uruchom Claude Code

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
