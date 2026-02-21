---
description: Use when user needs to configure Google Ads API credentials, set up authentication, connect to Google Ads, or mentions credentials/client_id/client_secret/developer_token/refresh_token
---

Konfiguracja danych uwierzytelniających Google Ads API.

**NIE każ użytkownikowi uruchamiać skryptów Python, kopiować kodu ani ręcznie generować refresh tokena.** System ma wbudowaną komendę `gads auth` która robi to automatycznie.

## Przeprowadź użytkownika krok po kroku

### Krok 1 — Czy masz dane?

Zapytaj: **Czy masz już Client ID, Client Secret i Developer Token z Google Cloud Console?**

- **Tak** → przejdź do kroku 3
- **Nie** → przejdź do kroku 2

### Krok 2 — Jak zdobyć dane (prostym językiem)

Wyjaśnij **krok po kroku**, bez żargonu:

1. **Developer Token** (klucz dostępu do API):
   - Zaloguj się na swoje konto Google Ads (menedżera/MCC)
   - Narzędzia i ustawienia → Konfiguracja → Centrum API
   - Skopiuj Developer Token

2. **Projekt w Google Cloud** (jednorazowo):
   - Wejdź na https://console.cloud.google.com
   - Kliknij "Nowy projekt" → nazwa dowolna → Utwórz
   - Menu boczne → API i usługi → Biblioteka
   - Wyszukaj "Google Ads API" → kliknij → **Włącz**
   - (Opcjonalnie) Wyszukaj "Google Sheets API" → **Włącz**

3. **Client ID i Client Secret**:
   - API i usługi → Dane logowania → Utwórz dane logowania → Identyfikator klienta OAuth
   - Jeśli pyta o "ekran zgody" — wybierz "Zewnętrzny", wpisz nazwę aplikacji (dowolna), dodaj swój email, zapisz
   - Typ aplikacji: **Aplikacja na komputer**
   - Kliknij Utwórz → **Skopiuj Client ID i Client Secret**

### Krok 3 — Uruchom autoryzację

Kiedy użytkownik ma dane, powiedz:

> Teraz uruchom w terminalu tę komendę — zapyta o Twoje dane i otworzy przeglądarkę do autoryzacji:

```
gads auth
```

Komenda:
1. Poprosi o **Client ID**, **Client Secret**, **Developer Token** i opcjonalnie **MCC ID**
2. Otworzy przeglądarkę — użytkownik loguje się na konto Google i klika "Zezwól"
3. **Refresh token wygeneruje się automatycznie**
4. Wszystko zapisze do `~/.gads/credentials.yaml`

### Krok 4 — Potwierdź

Po zakończeniu `gads auth` sprawdź czy plik istnieje:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import yaml
cred_path = Path.home() / ".gads" / "credentials.yaml"
if cred_path.exists():
    with open(cred_path) as f:
        creds = yaml.safe_load(f)
    has_refresh = bool(creds.get("refresh_token"))
    print(f"Credentials: OK")
    print(f"Refresh token: {'OK' if has_refresh else 'BRAK — uruchom gads auth ponownie'}")
else:
    print("Brak pliku credentials.yaml — uruchom: gads auth")
```

### Krok 5 — Dalej

Po udanej konfiguracji powiedz:

> Dane zapisane! Teraz możemy dodać Twoje konto Google Ads. Napisz **"Dodaj konto"** albo podaj mi ID konta (10 cyfr).

## Ważne

- **NIGDY** nie każ użytkownikowi kopiować skryptów Python do generowania tokena
- **NIGDY** nie każ ręcznie edytować credentials.yaml (chyba że coś nie działa)
- **ZAWSZE** kieruj na `gads auth` — robi wszystko automatycznie
- Jeśli `gads auth` nie działa (np. port zajęty) — powiedz żeby zamknął przeglądarkę i spróbował ponownie
- Język prosty, branżowy — użytkownik to specjalista Google Ads, nie programista
