# BDOS AI — Changelog

## v1.0.0 (11-12.03.2026)

### Wersja
- Bump do v1.0.0 — pierwsza stabilna wersja

### Bezpieczeństwo i guard
- Pre-tool guard Windows — naprawiony regex dla `python.exe` i sciezek w cudzyslowach
- Pre-tool guard `!=` — eliminacja false positive (guard blokowal poprawne porownania)
- Keyword match type safety — guard ostrzega przed wlaczeniem keyword w zlym match type
- Polityka mutacji — dozwolony `client.mutate()` jako fallback gdy `mutations.py` nie ma danej mutacji (SafetyLimits nadal aktywne)

### Fork mode
- Wykrywanie fork mode — fallback na upstream remote URL gdy config nie ma `fork.enabled` (+ auto-zapis do configu)
- Intenty w fork mode — pominiete w startup bannerze i skill update (niepotrzebne gdy git sledzi zmiany)

### Update
- Regenerate zawsze — `bdos update` odpala regenerate nawet gdy "up to date" (fix po recznym git pull)
- Hooki Python — kolejnosc szukania zmieniona na `python3` > `python3.13` > `python3.12` (fix Homebrew z brakujacymi paczkami)

### Kampanie i mutacje
- Bidding strategy — poprawny odczyt/zapis per typ kampanii (PMax, Search, Shopping, Display) + walidacja wartosci
- RSA — heredoc dla skryptow z tekstem reklam (fix `!` w bash), sprawdzanie wielu ad group, reguly etykiet

### Skille
- bdos-setup — checklist na gorze sekcji A + krok 4 (sezonowosc) oznaczony jako OBOWIAZKOWY
