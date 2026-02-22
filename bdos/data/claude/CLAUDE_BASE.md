# BDOS — Google Ads Management System

CLI do zarządzania kontami Google Ads. Python 3.12+.

## ZANIM ZROBISZ COKOLWIEK — przeczytaj bazę wiedzy

System ma bazę wiedzy w `bdos/data/`. **MUSISZ** przeczytać odpowiedni plik ZANIM wykonasz akcję:

| Akcja | Przeczytaj NAJPIERW |
|-------|-------------------|
| Diagnoza / analiza konta | `bdos/data/knowledge-diagnostics.md` + `bdos/data/knowledge-scripts.md` |
| Tworzenie kampanii / reklam / keywords | `bdos/data/knowledge-creation.md` |
| Strategia / budżet / skalowanie | `bdos/data/knowledge-strategy.md` |
| Analiza cenowa / Price Panda | `bdos/data/knowledge-pricing.md` |
| Pisanie dowolnego skryptu | `bdos/data/knowledge-scripts.md` |

**knowledge-scripts.md** zawiera prawidłowe API obiektów (QueryResult, Finding, DiagnosticReport), encje SCHEMA, pułapki GAQL. Bez tego będziesz zgadywać nazwy atrybutów i skrypt się wysypie.

**knowledge-account-learner.md** (`bdos/data/knowledge-account-learner.md`) — jak działa system uczenia się konta. CZYTAJ i ZAPISUJ kontekst Account Learnera przy KAŻDEJ pracy z kontem.

**NIE ZGADUJ API** — przeczytaj knowledge-scripts.md. Każdy błąd = crash i zła jakość doświadczenia użytkownika.

## Core Learner — uczenie się z błędów

Gdy napotkasz błąd API lub skryptu:

1. **Napraw go** — od razu, nie pytaj użytkownika czy chce naprawić
2. **Zapisz pattern przez Core Learner** — żeby system rozpoznał go następnym razem:
   ```python
   ctx.core_learner.record(
       pattern="fragment tekstu błędu",
       message="Czytelny opis co poszło nie tak",
       fix="Co zrobić żeby naprawić",
   )
   ```
3. **Dopisz lekcję do `my/knowledge/api-lessons.md`** — trwała wiedza, przeżywa restart sesji:
   - Co się stało (błąd)
   - Dlaczego (przyczyna)
   - Jak naprawić (rozwiązanie)
   - Uruchom `bdos update --regenerate` po zapisie

**Przed każdym zapytaniem API** sprawdź czy znany pattern:
```python
match = ctx.core_learner.match("tekst błędu")
if match:
    print(f"Znany problem: {match['message']}\nFix: {match['fix']}")
```

System uczy się **na dwóch poziomach**:
- **Core Learner (error_patterns w store.db)** — automatyczny pattern matching, szybki, per-maszyna
- **my/knowledge/api-lessons.md** — opis lekcji, czytelny dla Claude w każdej sesji

Im więcej pracujesz, tym mniej błędów — system pamięta rozwiązania.

## Gdzie zapisywać pliki — WAŻNE

Katalog `bdos/` to **core systemu** — nadpisywany przy aktualizacji. **NIGDY nie edytuj plików w `bdos/`** chyba że użytkownik jest twórcą systemu i jawnie tego chce.

Pliki użytkownika **ZAWSZE** zapisuj w `my/`:

| Co | Gdzie | Przykład |
|----|-------|---------|
| Nowa wiedza | `my/knowledge/nazwa.md` | `my/knowledge/moje-zasady-reklam.md` |
| Nowy skill (auto-wywoływany) | `my/skills/nazwa/SKILL.md` | `my/skills/weekly-report/SKILL.md` |
| Nowa komenda (ręczna) | `my/commands/nazwa.md` | `my/commands/audit-checklist.md` |
| Nowy moduł Python | `my/extensions/nazwa.py` | `my/extensions/custom_report.py` |
| Dodatkowe instrukcje | `my/CLAUDE.md` | edytuj istniejący plik |

Po dodaniu/zmianie pliku w `my/` uruchom: `bdos update --regenerate` — to przebuduje CLAUDE.md i zsynchronizuje skille/komendy.

**WAŻNE**: Gdy użytkownik prosi o zapamiętanie czegoś, dodanie wiedzy, stworzenie komendy lub skilla — **zapisz plik w odpowiednim katalogu `my/` i od razu uruchom** `bdos update --regenerate` **żeby zmiany były aktywne**. Nie każ użytkownikowi robić tego ręcznie.

**Nie używaj prefixu `bdos-`** w nazwach skilli/komend użytkownika — zarezerwowany dla bazowych skilli systemu.

## Dla kogo

Produkt dla specjalistów Google Ads, właścicieli agencji reklamowych i e-commerce managerów. Użytkownicy znają Google Ads, nie muszą znać Pythona. Wszelkie komunikaty, warningi i instrukcje — pisać zrozumiałym językiem branży reklamowej, bez żargonu programistycznego.

## Struktura

```
bdos/
├── cli.py                  # Typer CLI
├── core/
│   ├── client.py           # Google Ads API wrapper (google-ads lib)
│   ├── core_learner.py     # Uczenie się z błędów API (wzorce, fixy)
│   ├── store.py            # SQLite: cache, snapshoty, op_log
│   ├── registry.py         # Wczytuje konta z ~/.bdos/accounts.yaml
│   └── formatter.py        # Wyniki → tekst (max 30 linii)
├── engine/
│   ├── query_engine.py     # Dynamiczny GAQL builder (SCHEMA + build + execute)
│   ├── rule_engine.py      # Reguły diagnostyczne z YAML konta
│   ├── operator.py         # Mutacje z dry-run, safety, logami
│   └── learner.py          # AccountLearner — uczenie się z historii konta (wzorce, sugestie)
└── integrations/
    ├── sheets.py           # Google Sheets API (odczyt/zapis)
    ├── pricing.py          # Analiza cenowa (Price Panda Pro → Sheets → raporty)
    └── notify.py           # Slack webhook, email
```

## Zależności

google-ads, typer, pydantic, pandas, pyyaml, rich

## Konfiguracja użytkownika (~/.bdos/)

accounts.yaml — wszystkie konta z regułami w jednym pliku
store.db — auto-tworzone

## Moduły — co robi każdy

**client.py**: wrapper na google-ads-python. query(gaql) → list[dict]. Konwertuje micros→waluta, enum→string. Retry przy rate limit. Loguje do store. **GaqlValidator** automatycznie waliduje GAQL przed wysłaniem (łapie != , OR, brak pola w SELECT). **_friendly_error()** zamienia surowe błędy API na czytelne komunikaty z sugestią naprawy.

**gaql_validator.py**: waliduje GAQL przed wysłaniem do API. Sprawdza: pole w WHERE musi być w SELECT, brak obsługi != i OR, podejrzane wartości micros. Wpięty automatycznie w client.query().

**core_learner.py**: uczenie się z błędów API. CoreLearner: record() zapisuje wzorzec, match() szuka pasującego, seed() wstawia pre-zdefiniowane wzorce. Tabela error_patterns w store.db.

**store.py**: SQLite z 6 tabelami: query_cache (hash klucz, zlib data, TTL), metric_snapshots (dzienne metryki per kampania), op_log (każda operacja), account_actions (log akcji per konto — AccountLearner), account_insights (wyciągnięte wnioski — AccountLearner), error_patterns (znane wzorce błędów — CoreLearner). Metoda sql() do surowych zapytań.

**registry.py**: wczytuje ~/.bdos/accounts.yaml, zwraca listę kont. Pydantic model: name, id, currency, rules[], safety{}.

**query_engine.py**: słownik SCHEMA definiuje encje (campaigns, keywords, search_terms, ads, adgroups, geo_performance, user_locations, location_targeting, proximity, geo_settings) z ich polami i metrykami Google Ads API. build(entity, metrics, filters, days, sort, limit) → GAQL string. Filtr "cost > 100" → "metrics.cost_micros > 100000000". execute() = build + client.query + cache. Encje z `no_date_range: True` (np. location_targeting, proximity) pomijają zakres dat. Encje z `base_filters` automatycznie dodają WHERE (np. campaign_criterion.type = 'LOCATION').

**rule_engine.py**: wczytuje reguły z YAML konta. Grupuje po entity — jedno zapytanie API per entity. Parsuje warunki: "cpa > 150 AND cost > 500". Dla compare: previous_period — liczy delty ze snapshotów. Wynik: DiagnosticReport z findings (severity, message, dane).

**operator.py**: set_budget, pause, enable, add_negatives, set_bid, create_rsa. Domyślnie dry-run (preview). Snapshot przed zmianą. Limity z safety w YAML konta. Loguje do op_log.

**learner.py**: AccountLearner — uczy się z historii użytkowania konta. record() loguje akcje, build_insights() wyciąga wzorce/progi/luki, get_suggestions() proponuje kolejne kroki, get_account_context() daje Claude sformatowane podsumowanie. Heurystyki, nie ML.

**sheets.py**: odczyt/zapis Google Sheets. `read_sheet_as_dicts()` → list[dict] z nagłówkami. Czytelne błędy przy braku scope.

**pricing.py**: analiza wpływu cen na wyniki kampanii. Czyta dane z Price Panda Pro (Google Sheets), koreluje zmiany cen z metrykami Google Ads. `build_report()` → PriceAnalysisReport (top performers, promo, overpriced, price-sensitive). Dataclasses: PriceRow, PriceChange, PriceImpact. Wymaga `price_sheet_id` w accounts.yaml.

**formatter.py**: for_text() max 30 linii. for_cli() z kolorami (rich). Nigdy surowe tabele.

## Kluczowe dataclassy — API obiektów

**WAŻNE**: Używaj DOKŁADNIE tych nazw atrybutów. NIE zgaduj — każdy błąd = crash.

**QueryResult** (zwracany przez `engine.execute()`):
```
.data: list[dict]      # ← TO iterujesz, NIE sam QueryResult!
.gaql: str             # zapytanie GAQL
.row_count: int
.from_cache: bool
.execution_ms: int
.account_id: str
.date_range: tuple[str, str]
```
Przykład: `result = engine.execute(...); for row in result.data:`

**DiagnosticReport** (zwracany przez `RuleEngine.run()`):
```
.account_name: str
.account_id: str
.findings: list[Finding]
.queries_executed: int
.execution_ms: int
.period: str           # ← NIE .days!
.high: list[Finding]   # property: severity == "high"
.medium: list[Finding] # property: severity == "medium"
.low: list[Finding]    # property: severity == "low"
.summary: dict         # {"total_issues", "high_count", "medium_count", "low_count"}
```

**Finding** (element diagnostyki):
```
.rule_name: str
.severity: str         # "high" / "medium" / "low"
.entity_type: str
.entity_name: str
.message: str
.raw_data: dict        # ← NIE .data!
```

## SCHEMA — encje QueryEngine

Używaj `engine.execute(entity=..., metrics=[...], filters=[...], days=N)` zamiast surowego GAQL.

| Encja | Pola | Metryki |
|-------|------|---------|
| campaigns | name, status, type, bid_strategy, budget, target_cpa, target_roas | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa, search_impr_share, search_lost_is_budget, search_lost_is_rank |
| adgroups | name, status, campaign, type | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa |
| keywords | keyword, match_type, quality_score, status, campaign, adgroup | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa |
| search_terms | term, campaign, adgroup, status | impressions, clicks, cost, conversions, conv_value |
| ads | ad_id, ad_type, status, strength, campaign, adgroup | impressions, clicks, cost, conversions, ctr |
| pmax_search_terms | term, campaign, campaign_type | impressions, clicks, cost, conversions, conv_value |
| geo_performance | campaign, campaign_type, campaign_status, country_id, location_type | impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc |
| user_locations | campaign, campaign_type, campaign_status, country_id, targeting_location | impressions, clicks, cost, conversions, conv_value |
| location_targeting | campaign, campaign_type, geo_target, bid_modifier, negative | _(brak — bez dat)_ |
| proximity | campaign, campaign_type, city, postal_code, radius, radius_units, negative | _(brak — bez dat)_ |
| geo_settings | name, status, type, positive_geo_type, negative_geo_type | _(brak — bez dat)_ |
| change_history | campaign, change_time, resource_type, operation, resource_name, changed_resource, changed_fields, new_resource, old_resource, user_email, client_type | _(brak — bez dat)_ |

**Derived metrics** (dodawane automatycznie): roas, conv_rate, cpc

**Przykład użycia:**
```python
result = ctx.engine.execute(
    entity="campaigns",
    metrics=["cost", "clicks", "conversions", "conv_value"],
    filters=["cost > 100", "status = ENABLED"],
    days=30, sort="cost desc", limit=20,
)
for row in result.data:  # ← .data, NIE sam result!
    print(row["name"], row["cost"], row["clicks"])
```

## Windows — encoding

**ZAWSZE** w ad-hoc skryptach na Windows dodawaj na początku:
```python
import sys
sys.stdout.reconfigure(encoding='utf-8')
```
I uruchamiaj z `PYTHONIOENCODING=utf-8` w zmiennej środowiskowej.
Bez tego polskie znaki (ą, ę, ź) crashują skrypt.

## Pułapki — PRZECZYTAJ ZANIM NAPISZESZ SKRYPT

Te błędy się powtarzają. **Każdy z nich = crash lub złe wyniki**:

### API i obiekty
- `engine.execute()` zwraca `QueryResult` — iteruj po `.data`, NIE po samym obiekcie
- `client.query()` zwraca **krótkie klucze** (`cost`, `name`, `clicks`) NIE gaql (`metrics.cost_micros`). Micros i enumy konwertowane automatycznie
- **WYJĄTEK**: `average_cpc` nadal w micros — dziel przez 1_000_000
- `Finding.raw_data` NIE `Finding.data`
- `DiagnosticReport.period` NIE `DiagnosticReport.days`
- `BdosContext` pole to `ctx.reg` NIE `ctx.registry`. Pola: ctx.client, ctx.engine, ctx.store, ctx.account_learner (AccountLearner), ctx.core_learner (CoreLearner), ctx.reg, ctx.account
- `Registry()` properties to NIE metody — pisz `reg.xyz` NIE `reg.xyz()`
- Klasa to `AdsClient` NIE `GoogleAdsClient`

### GAQL
- **GAQL nie obsługuje OR** — trzeba osobne zapytania
- **GAQL nie obsługuje !=** — użyj NOT IN lub osobnych filtrów
- **Pole w WHERE musi być też w SELECT** — inaczej GaqlValidator rzuci błąd
- **ZAWSZE** konwersje by conversion time: `metrics.conversions_by_conversion_date` i `metrics.conversions_value_by_conversion_date` (wymaga `segments.date`). `engine.execute()` z `days=N` robi to automatycznie — ale przy surowym GAQL (`client.query()`) musisz dodać `segments.date` ręcznie

### Ad-hoc skrypty
- **ZAWSZE** `from bdos import connect; ctx = connect("alias")` — NIGDY ręczne importy Registry/AdsClient/Store
- **ZAWSZE** na Windows: `import sys; sys.stdout.reconfigure(encoding='utf-8')` na początku skryptu
- **ZAWSZE** uruchamiaj z `PYTHONIOENCODING=utf-8`
- Python: `!=` nie `\!=`
- **NIE wymyślaj testowych ID** — pytaj użytkownika o prawdziwe
- **Aliasy kont — NIE zgaduj separatora!** Mogą być myślniki (`firma-pl`) LUB kropki (`firma.sk`). Gdy użytkownik poda "firma sk" — sprawdź `Registry().aliases()` zanim użyjesz aliasu

### Dane i metryki
- **ZAWSZE filtruj po status = ENABLED** — wyłączone/wstrzymane nie mają sensu
- **Pobieraj TYLKO dane z wydatkami > 0** w danym okresie
- **Sortuj od największych wydatków** — najważniejsze na górze
- **ZAWSZE prezentuj w tabelkach** z wartością konwersji (conv_value)
- **Nad każdą tabelką z danymi** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*
- **ROAS** — format procentowy (551% nie 5.51x). Pisz "Conv.Rate" nie "CR"
- **NIE pokazuj aliasów** użytkownikom — pokazuj nazwę konta
- **Historia zmian** — `engine.changes_by_label(label)` pobiera zmiany z Google Ads po etykiecie

## CLI

bdos accounts | query | diagnose | compare | op | init | rules | log | cache | config | auth | update

## Kalkulacje

Kod liczy. Claude interpretuje. NIGDY nie licz ręcznie metryk z surowych danych.
Wszystkie derived metrics (ROAS, CPA, CPC, CR, budget utilization, change%)
są pre-kalkulowane przez QueryEngine._add_derived() i RuleEngine._change_pct.
Jeśli brakuje kalkulacji — dodaj ją do kodu, nie licz w odpowiedzi.

## Ad-hoc skrypty — ZAWSZE używaj connect()

```python
from bdos import connect
ctx = connect("alias-konta")
# ctx.client, ctx.engine, ctx.store, ctx.account_learner, ctx.core_learner, ctx.account, ctx.customer_id
```

**NIGDY** nie pisz ręcznie importów Registry/AdsClient/Store. `connect()` eliminuje błędy z nazwami klas, kolejnością argumentów i encodingiem stdout.

## Workflow — co robić gdy użytkownik...

### Pierwsze uruchomienie
Sprawdź `~/.bdos/accounts.yaml`. Jeśli brak → zaproponuj dodanie konta: "Napisz np. *Dodaj konto* albo użyj komendy `/bdos-add-account`".
Jeśli komendy `bdos` nie działają lub jest błąd połączenia z API → powiedz: "Sprawdź konfigurację wg instrukcji w README.md".

### "Pokaż konta" / "Moje konta"
`Registry().all()` → tabelka z kolumnami: **Konto | ID | Reguły** (✅ ustalone / ❌ brak). Podsumowanie: ile kont, pod jakim MCC. Kolumna Reguły jest OBOWIĄZKOWA — użytkownik musi widzieć które konta mają ustalone reguły. NIE pokazuj waluty w tabeli.

### Konto bez reguł / kontekstu biznesowego — ZAWSZE proponuj konfigurację

Gdy pracujesz z kontem (`account.configured == False` lub `len(account.rules) == 0`), **zanim zaczniesz analizę/optymalizację**, zaproponuj:

> Dla tego konta nie mam jeszcze reguł ani kontekstu biznesowego (cel, targety, progi). Chcesz to teraz ustawić? Zajmie to 2 minuty — zapytam o cel konta i dopasowuję reguły do danych.

Jeśli użytkownik odmówi → pracuj bez reguł, ale **nie pytaj ponownie w tej sesji**.
Jeśli użytkownik się zgodzi → uruchom `/bdos-setup`.

**NIGDY nie pisz** "konto nie jest skonfigurowane" — użytkownik może pomyśleć, że chodzi o konfigurację konta Google Ads. Pisz konkretnie czego brakuje: **reguł, kontekstu biznesowego, celów optymalizacji**.

### "Sprawdź/zdiagnozuj konto X" / "Wyniki konta X"
1. `account = Registry().get(alias)`
2. Jeśli brak reguł → zaproponuj konfigurację (patrz wyżej)
3. **Przeczytaj kontekst Account Learnera**: `AccountLearner(Store()).get_account_context(account.id)` — uwzględnij insighty i sugestie
4. Przed analizą przeczytaj `bdos/data/knowledge-diagnostics.md`
5. Uruchom `RuleEngine(engine, store).run(account, days)` LUB ad-hoc query przez QueryEngine
6. Wyniki posortowane: high → medium → low
7. **Zapisz akcję**: `learner.record(account.id, "diagnose", detail={...})`

### "Dodaj konto" → `/bdos-add-account`

### "Pokaż/zmień reguły" → `/bdos-setup`

### "Zmień budżet / wstrzymaj / wyklucz frazy"
Operator module (dry-run domyślnie). Przeczytaj `bdos/data/knowledge-creation.md` przed tworzeniem reklam.
**Po akcji**: `learner.record(account.id, "optimize_budget"|"optimize_pause"|"optimize_negatives", entity_name=..., metrics={...})`

### "Twórz kampanię / reklamę / keywords"
Przeczytaj `bdos/data/knowledge-creation.md`. Operator module z dry-run.

### "Strategia / bid strategy / budżet / skalowanie"
Przeczytaj `bdos/data/knowledge-strategy.md`.

### "Analiza cen / promocje / pricing / Price Panda"
Przeczytaj `bdos/data/knowledge-pricing.md`. Użyj `/bdos-price-panda` lub ręcznie:
1. Sprawdź `account.price_sheet_id` (jeśli brak → zapytaj o ID arkusza)
2. `from bdos.integrations.pricing import build_report`
3. `report = build_report(account, reg, target_roas=...)`
4. Prezentacja w tabelkach — podsumowanie, top performers, promo, overpriced, price-sensitive
5. **Po analizie**: `learner.record(account.id, "analyze_pricing", detail={...})`

### Account Learner — kiedy czytać/pisać

**Przed analizą konta** — zawsze przeczytaj kontekst:
```python
from bdos import connect
ctx = connect("alias-konta")
print(ctx.account_learner.get_account_context(ctx.account.id))
```

**Po każdej akcji na koncie** — zapisz co zrobiłeś:
```python
ctx.account_learner.record(ctx.account.id, action_type, entity_type=..., entity_name=...,
                   detail={...}, context={...}, metrics={...})
```

action_type: `diagnose`, `query`, `analyze_search_terms`, `analyze_geo`, `analyze_quality_score`, `analyze_rsa`, `analyze_competitors`, `analyze_bid_strategy`, `analyze_budget_pacing`, `analyze_device`, `analyze_schedule`, `analyze_audience`, `analyze_pricing`, `optimize_budget`, `optimize_pause`, `optimize_enable`, `optimize_negatives`, `optimize_bid`, `optimize_rsa`

**Periodycznie** (np. raz na sesję):
```python
learner.build_insights(account_id)  # przelicz wzorce, progi, luki
```

## Wiedza użytkownika

<!-- KNOWLEDGE_USER -->

## Dodatkowe instrukcje

<!-- CLAUDE_USER -->

## Konwencje

Type hints. Pydantic do YAML. Dataclasses na wyniki. Dependency injection. Pytest + fixtures w tests/fixtures/.
