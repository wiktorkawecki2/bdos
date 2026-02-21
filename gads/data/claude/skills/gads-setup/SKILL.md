---
description: Use when user needs to configure Google Ads API credentials, set up authentication, connect to Google Ads, or mentions credentials/client_id/client_secret/developer_token/refresh_token
---

Konfiguracja danych uwierzytelniających Google Ads API.

## BEZPIECZEŃSTWO — KRYTYCZNE

**NIGDY nie proś użytkownika o wklejanie Client ID, Client Secret, Developer Token ani Refresh Token w chat ani w terminalu.**

Te dane to klucze do kont Google Ads klienta. Credentials muszą być wpisane ręcznie w pliku, poza Claude Code.

**NIGDY nie otwieraj, nie czytaj, nie wyświetlaj pliku `~/.gads/credentials.yaml`.**

## Krok 1 — Zbierz dane

Wyjaśnij klientowi **prostym językiem** jakie 3 dane potrzebuje i skąd je wziąć:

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

## Krok 2 — Wpisz credentials do pliku

Powiedz DOKŁADNIE tak:

> Otwórz plik `~/.gads/credentials.yaml` w dowolnym edytorze tekstu (Notatnik, TextEdit, VS Code — cokolwiek).
>
> Szablon znajdziesz w `examples/credentials.yaml` w katalogu projektu. Skopiuj go do `~/.gads/credentials.yaml` i uzupełnij swoimi danymi: Client ID, Client Secret, Developer Token. Pole MCC ID uzupełnij jeśli masz konto menedżera.
>
> Zapisz plik i wróć tutaj. Napisz **"gotowe"**.

Jeśli klient nie wie jak otworzyć plik:
- **Windows**: `notepad %USERPROFILE%\.gads\credentials.yaml`
- **Mac**: `open -e ~/.gads/credentials.yaml`

**NIE otwieraj pliku credentials.yaml w Claude Code. NIE czytaj go. NIE wyświetlaj jego treści.**

## Krok 3 — Wygeneruj refresh token

Gdy klient powie "gotowe":

> Teraz w terminalu (poza Claude Code) uruchom:
>
> `gads auth`
>
> Otworzy się przeglądarka — zaloguj się na konto Google z dostępem do Google Ads i kliknij **Zezwól**. Refresh token zapisze się automatycznie do pliku.

## Krok 4 — Sprawdź połączenie

Po zakończeniu `gads auth` sprawdź czy działa:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from gads.core.registry import Registry
reg = Registry()
print(f"Credentials: OK" if reg.credentials else "BRAK")
```

Jeśli błąd — **NIE proś o pokazanie credentials**. Powiedz klientowi żeby sam sprawdził plik w edytorze tekstu.

## Krok 5 — Dalej

Po udanej konfiguracji:

> Dane zapisane! Teraz możemy dodać Twoje konto Google Ads. Napisz **"Dodaj konto"** albo podaj mi ID konta (10 cyfr).

## Ważne

- **NIGDY** nie każ użytkownikowi wklejać credentials w chat
- **NIGDY** nie czytaj ~/.gads/credentials.yaml
- **NIGDY** nie każ kopiować skryptów Python do generowania tokena
- Język prosty, branżowy — użytkownik to specjalista Google Ads, nie programista
