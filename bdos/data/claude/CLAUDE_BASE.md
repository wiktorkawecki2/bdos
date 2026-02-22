# BDOS — Google Ads Management System

CLI do zarządzania kontami Google Ads. Python 3.12+.

## Baza wiedzy

Szczegółowa wiedza ekspercka jest w `bdos/data/knowledge-*.md`. Skille mają ją wstrzykniętą automatycznie (INJECT). Gdy piszesz skrypt **bez skilla** — przeczytaj odpowiedni plik:

- **knowledge-scripts.md** — API obiektów, SCHEMA, pułapki GAQL (OBOWIĄZKOWY przy pisaniu skryptów)
- **knowledge-diagnostics.md** — zasady analizy, enumy, lokalizacje per typ kampanii
- **knowledge-creation.md** — tworzenie kampanii, reklam, keywords
- **knowledge-strategy.md** — strategia, bid strategy, skalowanie
- **knowledge-pricing.md** — analiza cenowa, Price Panda
- **knowledge-account-learner.md** — system uczenia się konta
- **knowledge-api-lessons.md** — lekcje z błędów API (tworzenie kampanii, listing group filters)

**NIE ZGADUJ API** — przeczytaj knowledge-scripts.md. Każdy błąd = crash.

## Core Learner — uczenie się z błędów

Gdy napotkasz błąd API lub skryptu:

1. **Napraw go** — od razu, nie pytaj użytkownika czy chce naprawić
2. **Zapisz pattern**: `ctx.core_learner.record(pattern="...", message="...", fix="...")`
3. **Dopisz lekcję do `bdos/data/knowledge-api-lessons.md`** — trwała wiedza, przeżywa restart sesji. Uruchom `bdos update --regenerate` po zapisie

**Przed zapytaniem API** sprawdź: `ctx.core_learner.match("tekst błędu")`

## Gdzie zapisywać pliki — WAŻNE

Katalog `bdos/` to **core systemu** — nadpisywany przy aktualizacji. **NIGDY nie edytuj plików w `bdos/`** chyba że użytkownik jest twórcą systemu i jawnie tego chce.

Pliki użytkownika **ZAWSZE** zapisuj w `my/`:

| Co | Gdzie | Przykład |
|----|-------|---------|
| Nowy skill (auto-wywoływany) | `my/skills/nazwa/SKILL.md` | `my/skills/weekly-report/SKILL.md` |
| Nowa komenda (ręczna) | `my/commands/nazwa.md` | `my/commands/audit-checklist.md` |
| Nowy moduł Python | `my/extensions/nazwa.py` | `my/extensions/custom_report.py` |
| Dodatkowe instrukcje | `my/CLAUDE.md` | edytuj istniejący plik |

Po dodaniu/zmianie pliku w `my/` uruchom: `bdos update --regenerate`.

**WAŻNE**: Gdy użytkownik prosi o zapamiętanie czegoś, stworzenie komendy lub skilla — **zapisz plik w odpowiednim katalogu `my/` i od razu uruchom** `bdos update --regenerate` **żeby zmiany były aktywne**.

**Nie używaj prefixu `bdos-`** w nazwach skilli/komend użytkownika — zarezerwowany dla bazowych skilli systemu.

## Dla kogo

Produkt dla specjalistów Google Ads, właścicieli agencji reklamowych i e-commerce managerów. Użytkownicy znają Google Ads, nie muszą znać Pythona. Wszelkie komunikaty — pisać zrozumiałym językiem branży reklamowej, bez żargonu programistycznego.

## Struktura

```
bdos/
├── cli.py                  # Typer CLI
├── core/
│   ├── client.py           # Google Ads API wrapper (query → list[dict], micros→waluta, enum→string)
│   ├── core_learner.py     # Uczenie się z błędów API (wzorce, fixy)
│   ├── store.py            # SQLite: cache, snapshoty, op_log, account_actions/insights, error_patterns
│   ├── registry.py         # Wczytuje konta z ~/.bdos/accounts.yaml (Pydantic)
│   └── formatter.py        # Wyniki → tekst (max 30 linii)
├── engine/
│   ├── query_engine.py     # GAQL builder (SCHEMA + build + execute + cache)
│   ├── rule_engine.py      # Reguły diagnostyczne z YAML konta → DiagnosticReport
│   ├── operator.py         # Mutacje z dry-run, safety, logami
│   └── learner.py          # AccountLearner — uczenie się z historii konta
└── integrations/
    ├── sheets.py           # Google Sheets API (odczyt/zapis)
    └── pricing.py          # Analiza cenowa (Price Panda Pro → raporty)
```

## Zależności

google-ads, typer, pydantic, pandas, pyyaml, rich

## Konfiguracja (~/.bdos/)

accounts.yaml — konta z regułami. store.db — auto-tworzone.

## Ściągawka API — skrócona

Pełna dokumentacja w `knowledge-scripts.md`. Tu minimum do pracy bez skilla:

**Ad-hoc skrypty**: `from bdos import connect; ctx = connect("alias")` — NIGDY ręczne importy.
**Windows**: `import sys; sys.stdout.reconfigure(encoding='utf-8')` na początku skryptu.

**Encje SCHEMA** (do `engine.execute(entity=...)`):
campaigns, adgroups, keywords, search_terms, ads, pmax_search_terms, geo_performance, user_locations, location_targeting, proximity, geo_settings, change_history

**Kluczowe atrybuty obiektów**:
- `QueryResult`: `.data` (list[dict] — iteruj po tym!), `.gaql`, `.row_count`, `.from_cache`, `.execution_ms`, `.account_id`, `.date_range`
- `DiagnosticReport`: `.findings`, `.high/.medium/.low`, `.period` (NIE .days!), `.summary`
- `Finding`: `.rule_name`, `.severity`, `.entity_type`, `.entity_name`, `.message`, `.raw_data` (NIE .data!)
- `BdosContext`: `ctx.client`, `ctx.engine`, `ctx.store`, `ctx.account_learner`, `ctx.core_learner`, `ctx.reg` (NIE .registry!), `ctx.account`

**Top pułapki**:
- Iteruj `result.data` NIE sam `result` | `.raw_data` NIE `.data` | `.period` NIE `.days` | `ctx.reg` NIE `ctx.registry`
- GAQL: brak OR i != | pole w WHERE musi być w SELECT | ZAWSZE konwersje by conversion time
- ROAS procentowy (551% nie 5.51x) | Conv.Rate nie CR | NIE pokazuj aliasów | sortuj po wydatkach

## Kalkulacje

Kod liczy. Claude interpretuje. NIGDY nie licz ręcznie metryk z surowych danych. Derived metrics (ROAS, CPA, CPC, CR) pre-kalkulowane przez QueryEngine._add_derived().

## CLI

bdos accounts | query | diagnose | compare | op | init | rules | log | cache | config | auth | update

## Workflow — co robić gdy użytkownik...

### Pierwsze uruchomienie
Sprawdź `~/.bdos/accounts.yaml`. Jeśli brak → zaproponuj `/bdos-add-account`.

### "Pokaż konta"
`Registry().all()` → tabelka: **Konto | ID | Reguły** (ustalone/brak). NIE pokazuj waluty.

### Konto bez reguł — ZAWSZE proponuj konfigurację

Gdy `account.configured == False` lub `len(account.rules) == 0`:

> Dla tego konta nie mam jeszcze reguł ani kontekstu biznesowego. Chcesz to teraz ustawić? Zajmie to 2 minuty.

Jeśli odmówi → pracuj bez reguł, nie pytaj ponownie. Jeśli się zgodzi → `/bdos-setup`.

### "Sprawdź/zdiagnozuj konto X"
1. `Registry().get(alias)` → sprawdź reguły
2. Przeczytaj kontekst: `ctx.account_learner.get_account_context(ctx.account.id)`
3. `RuleEngine(engine, store).run(account, days)` lub QueryEngine
4. Wyniki: HIGH → MEDIUM → LOW
5. Zapisz: `ctx.account_learner.record(account.id, "diagnose", detail={...})`

### "Dodaj konto" → `/bdos-add-account`
### "Pokaż/zmień reguły" → `/bdos-setup`

### "Zmień budżet / wstrzymaj / wyklucz frazy"
Dry-run domyślnie. Po akcji: `ctx.account_learner.record(...)`.

### "Twórz kampanię / reklamę / keywords"
Przeczytaj `knowledge-creation.md`. Dry-run domyślnie.

## Bezpieczeństwo zmian — KRYTYCZNE

**Przed KAŻDĄ zmianą na koncie** stosuj poniższe zasady. Naruszenie = potencjalna strata pieniędzy klienta.

### NIGDY nie rób bez wyraźnej zgody użytkownika

| Operacja | Ryzyko | Co robić |
|----------|--------|----------|
| **Usuwanie kampanii** | KRYTYCZNE | **NIGDY nie usuwaj.** Zaproponuj wstrzymanie. Usunięta kampania = utrata historii, Quality Score, danych. |
| **Usuwanie grup reklam, reklam, keywords** | WYSOKIE | **NIGDY nie usuwaj.** Wstrzymaj (PAUSED). Usunięte elementy nie do odzyskania. |
| **Usuwanie/przebudowa struktury produktów** (listing group filters w PMax/Shopping) | WYSOKIE | **ZAWSZE pytaj i pokaż dokładnie co się zmieni.** Błąd = kampania bez targetowania. |
| **Duża zmiana budżetu** (>30%) | WYSOKIE | Pokaż: stary → nowy, zmiana %, ostrzeż o wpływie na Smart Bidding. Learning period 7-14 dni. |
| **Kampania bez targetowania geo** | WYSOKIE | **NIGDY nie zostawiaj kampanii bez lokalizacji.** Sprawdź geo po każdej zmianie ustawień kampanii. |
| **Wstrzymywanie kampanii z dobrymi wynikami** | WYSOKIE | Sprawdź metryki (ROAS, konwersje, udział w kosztach). Ostrzeż jeśli kampania dowozi kluczowe wyniki. |
| **Broad match keywords** | ŚREDNIE | **ZAWSZE pytaj użytkownika.** Nigdy nie dodawaj broad match bez zgody. Domyślnie: exact + phrase. |
| **Włączanie automatycznych rekomendacji Google** (auto-apply) | ŚREDNIE | **NIGDY nie włączaj.** Ostrzeż użytkownika jeśli są włączone. |

### Zasada ogólna

**Wstrzymaj zamiast usuwać. Pytaj zamiast zakładać. Mniej zmian naraz.**

- Jedna zmiana = jeden czynnik. Nie zmieniaj budżetu i strategii jednocześnie.
- Po każdej zmianie: monitoring 3 dni zanim ocenisz wyniki.
- Budżet: max +20% na tydzień (większe skoki destabilizują Smart Bidding).
- Przed wstrzymywaniem kampanii pokaż jej udział w konwersjach i wartości na koncie.

### Etykiety zmian — OBOWIĄZKOWE

**ZAWSZE** dodawaj etykietę `BDOS:DD.MM` (np. `BDOS:22.02`) do KAŻDEJ kampanii, którą tworzysz lub modyfikujesz na koncie Google Ads. Etykiety tylko na poziomie kampanii — nie na grupach reklam, reklamach ani słowach kluczowych.

Jeśli konto ma `skip_labels: true` w regułach — nie dodawaj etykiet.

### "Strategia / bid strategy / skalowanie"
Przeczytaj `knowledge-strategy.md`.

### "Analiza cen / Price Panda"
Przeczytaj `knowledge-pricing.md`. Użyj `/bdos-price-panda`.

### Account Learner — historia akcji
System loguje jakie analizy i zapytania były robione per konto.
- **Przed analizą**: `ctx.account_learner.get_account_context(ctx.account.id)`
- **Po akcji**: `ctx.account_learner.record(account_id, action_type, ...)`

### Historia zmian na koncie
Kto co zmienił, kiedy — przez Google Ads Change History:
```python
result = ctx.engine.execute(entity="change_history", days=30, limit=100)
```

## Dodatkowe instrukcje

<!-- CLAUDE_USER -->

## Konwencje

Type hints. Pydantic do YAML. Dataclasses na wyniki. Dependency injection. Pytest + fixtures w tests/fixtures/.
