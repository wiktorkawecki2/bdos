# BDOS AI — Changelog

## v1.0.4 (17.03.2026)

### Sezonowość — nowy moduł i skill
- Nowy moduł `bdos/tools/seasonality.py` — analiza sezonowości konta na 4 poziomach
- `monthly_overview(ctx)` — przegląd 13 miesięcy, automatyczny zapis sezonowości do profilu konta (`seasonality` + `last_year_monthly`)
- `analyze(ctx)` — porównanie 30d vs ub.r. z 4 warstwami:
  - **Kampanie** — pełne konto (totals z `campaigns` entity, nie `shopping_performance`)
  - **Product types** — z `shopping_performance`, porównanie per typ + lookahead na następny miesiąc
  - **Brands** — porównanie per marka produktu
  - **Produkty** — drill-down: niedowydatki, marnotrawcy, top performers (z item_id)
- `coverage` — ile % wydatków/wartości konta pokrywają dane produktowe (konta lead gen = 0%, pełna analiza przez warstwę kampaniową)
- Nowy skill `/bdos-sezonowosc` — procedura krok po kroku, prezentacja w języku klienta
- Routing w CLAUDE_BASE: "sezonowość / czy wydajemy odpowiednio / budżety vs sezon" → `/bdos-sezonowosc`

### Mutacje — harmonogram reklam
- `set_ad_schedule(ctx, campaign, days, start_hour, end_hour, dry_run)` — ustawia harmonogram wyświetlania. Domyślnie Pon-Pt 6:00-18:00. Automatycznie czyści istniejące harmonogramy
- `remove_ad_schedule(ctx, campaign, dry_run)` — usuwa harmonogram (reklamy całą dobę)
- Nowe enumy: `DAY_MONDAY..DAY_SUNDAY`, `MINUTE_ZERO..MINUTE_FORTY_FIVE`

### Mutacje — manage_listing_groups z item_id
- `manage_listing_groups` — nowy parametr `item_ids` do exclude/include po `product_item_id` (nie tylko `product_type`)
- `_make_dimension("item_id", value)` — obsługa wymiaru item_id w listing group filters
- `_resolve_campaign` — akceptuje `int` oprócz `str` (auto-konwersja)

### Bezpieczeństwo zmian
- Nowa reguła: wstrzymywanie kampanii PMax z listing groups per item_id → sprawdź czy te same item_id nie są EXCLUDED w innych kampaniach
- Etykiety zmian — precyzja: pytaj o etykiety na reklamach/keywords **tylko dla Search**. PMax, Shopping, Display nie mają tradycyjnych reklam/keywords — nie pytaj

### Wiedza i pułapki
- Pułapka `MinuteOfHour.ZERO = 2` (nie 0!) — proto enumy z logicznym zerem ≠ proto 0. Dotyczy DayOfWeek, MinuteOfHour i każdego enuma gdzie wartość "zero/pierwsza" ma int > 0
- Dane klientów w core — `"unikalnekosmetyki.pl"` → `"example-shop.pl"`, `"vin in"` → `"marka X"` (core jest publiczny)

### Onboarding
- Nowe szablony: `onboarding-mcp-mac.md`, `onboarding-mcp-windows.md` — instrukcje MCP
- Zaktualizowany `onboarding-mac.md`

## v1.0.3 (15.03.2026)

### Kontekst konta — automatyczny
- `ctx.context` — nowe property na BdosContext, zwraca podsumowanie konfiguracji konta (cel, targety, preferencje, sezonowość z kierunkiem, todos, reguły, safety)
- Claude sprawdza kontekst po `connect()` i uwzględnia w odpowiedziach — np. odnosi wyniki do target ROAS/CPA, ostrzega o sezonowości, respektuje preferencje klienta
- Kontekst nie jest printowany w output skryptu — Claude wplata go naturalnie w analizę

### Preferencje klienta
- Nowe pole `profile.preferences` (lista stringów) w modelu Account — jawne zasady klienta (np. "nie chce broad match", "max 2000/msc na PMax")
- Claude respektuje preferencje — jeśli zadanie koliduje z preferencją, informuje i pyta zamiast robić
- Preferencje wyświetlane osobno od notatek — czytelne, łatwe do egzekwowania

### Sezonowość z kierunkiem
- Kontekst konta pokazuje bieżący miesiąc + trend na następny (np. "norma (108%) → norma (113%) ↗")
- Strzałki ↗/↘ pomagają przy rekomendacjach skalowania i budżetów

### Todos w kontekście
- Kontekst konta zawiera liczbę pending zadań i zaległych — specjalista od razu wie co zostało niedokończone

### Nowy skill — bdos-pmax-channels
- Analiza kanałów PMax — gdzie idą wydatki (Shopping, Search, Display, YouTube, Gmail, Discover)
- Automatyczna klasyfikacja typu PMax: feed-only / no-feed / full PMax
- Wykrywanie engaged-view conversions — konwersje po obejrzeniu 10s+ wideo (nadmuchują ROAS)
- Analiza landing pages — na jakie strony PMax wysyła ruch per kanał
- Red flagi: kanibalizacja Search, marnowanie budżetu na YouTube/Display, brand w PMax

### Mutacje
- `add_negatives` — parametr `match_type` teraz wymagany (exact/phrase/broad). Brak auto-zgadywania na podstawie ilości słów
- `remove_negatives` — nowa mutacja, usuwa wykluczające słowa kluczowe z kampanii (wszystkie match type danej frazy)

### Wiedza i pułapki
- Filtrowanie kampanii po nazwie — dodane do "Top pułapki" w CLAUDE_BASE (zawsze filtruj po campaign ID, nigdy po nazwie)
- `landing_page_view` dodany do listy niekompatybilnych z `_by_conversion_date`
- PMax negative keywords obsługują wszystkie match type (exact, phrase, broad) — potwierdzone testami na żywym koncie
- `client.query()` zwraca enumy jako lowercase — `.upper()` przed lookup w CHANNEL_MAP

### Instrukcje CLAUDE_BASE
- Nowa sekcja "Kontekst konta — automatyczny" z zasadami jak reagować na kontekst w odpowiedziach

## v1.0.2 (15.03.2026)

### Fork mode — intenty z nadpisanych zmian
- Gdy upstream nadpisuje zmiane klienta w core, automatycznie tworzony intent z celem (z commit message klienta) i kodem
- Claude reimplementuje zmiane na nowym kodzie upstream, rozumiejac cel — nie tylko surowy diff
- Startup banner w fork mode pokazuje tylko intenty z fork_update (source: fork_update)
- `git log --no-merges --first-parent` do wyciagania commit message klienta (pomija merge commity)

### Update — fixy
- `my/.last_update_sha` dodany do `.gitignore` — nie blokuje update
- Auto-untrack `.last_update_sha` w fork_update jesli klient go commitnal wczesniej
- `git config pull.rebase false` ustawiany przez instalator — brak bledow "divergent branches"

## v1.0.1 (15.03.2026)

### Srodowisko Python (uv)
- Nowy menedzer pakietow **uv** — automatyczne pobieranie Python 3.12, izolowane srodowisko `.venv/`, pinowane wersje paczek (`uv.lock`)
- `INSTALUJ.sh` — uv zamiast Homebrew + pip. Krok z Homebrew usuniety z onboardingu
- `INSTALUJ.bat` — uv zamiast winget Python + pip. `.venv\Scripts` dodawane do stalego PATH
- Wrapper `/usr/local/bin/bdos` na macOS — komenda `bdos` dziala globalnie bez aktywacji venv
- Pelna kompatybilnosc wsteczna — obecni klienci bez `.venv` uzywaja pip jako fallback

### Update
- `_find_uv()` — szuka uv w `~/.local/bin` i `~/.cargo/bin` gdy nie ma go w PATH
- `uv sync --all-extras` w updaterze gdy `.venv` istnieje
- `fork_update()` — `uv.lock` i `.python-version` traktowane jako upstream-wins przy konfliktach

### Hooki Claude Code
- `_python_cmd()` — hooki najpierw sprawdzaja `.venv/bin/python` (Mac) i `.venv/Scripts/python` (Windows), potem fallback na PATH

### PDF
- Zmniejszone odstepy naglowkow i separatorow — lepsze uzycie przestrzeni na stronie

### Onboarding
- Zaktualizowane instrukcje Mac i Windows — usunieto kroki Homebrew/winget Python
- Skrocona sekcja bezpieczenstwa — lepsze lamanies stron w PDF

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
