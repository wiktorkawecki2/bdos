# Wiedza domenowa — Analiza kampanii Google Ads

## 1. Zasady analizy kampanii

### Filtrowanie danych — dwa tryby

**Diagnostyka bieżąca** (sprawdź konto, zdiagnozuj, zoptymalizuj):
- **ZAWSZE filtruj po `cost > 0`** w analizowanym okresie — to jedyny potrzebny warunek
- Dotyczy WSZYSTKIEGO: metryk, ustawień (geo, bid strategy), search terms, rekomendacji
- Kampania bez wydatków = nie działa w praktyce, nie diagnozuj jej
- **Sortuj od największych wydatków** — najważniejsze na górze
- **Wyjątek: nowe kampanie** — gdy użytkownik pyta o sprawdzenie ustawień, słów kluczowych lub reklam nowej kampanii (która jeszcze nie zdążyła wydać), diagnozuj po `status = ENABLED`

**Zakres grup reklam** (przy audycie reklam / keywords w kampanii):
- Najpierw sprawdź **status grup reklam** w kampanii
- Raportuj TYLKO grupy reklam **enabled** lub **paused z wydatkami > 0** w analizowanym okresie
- **Paused grupy bez wydatków → pomijaj** — nie analizuj ich reklam, nie raportuj jako problem

**Analiza historyczna** (trendy, sezonowość, porównania okresów):
- **NIE filtruj po statusie** — bierz wszystkie kampanie z kosztem > 0 w danym okresie
- Kampania która wtedy działała, a dziś jest wstrzymana/usunięta — nadal generowała ruch i konwersje
- Filtrowanie po ENABLED obcina historyczne dane i fałszuje obraz

### Zakres dat
- **Zawsze do WCZORAJ** — dane z dzisiaj są niekompletne, pomijamy
- "Ostatnie N dni" = N dni wstecz od wczoraj
- BETWEEN jest inclusive, więc: `end = today - 1 dzień`, `start = end - N dni`
- Przykład: "ostatnie 31 dni" gdy dziś 18.02 → 2026-01-17 — 2026-02-17

### Geo targeting — PRESENCE vs PRESENCE_OR_INTEREST
- `PRESENCE` = prawidłowe ustawienie geo dla biznesów lokalnych (fizycznie w lokalizacji)
- `PRESENCE_OR_INTEREST` = złe dla lokalnych (wyświetla się ludziom szukającym O mieście, nie w nim)
- `SEARCH_INTEREST` = najgorsze dla lokalnych (tylko zainteresowani, nie w lokalizacji)

## 2. Rozpoznawanie kampanii brandowych

Kampanię Brand rozpoznajemy wieloetapowo:

1. **Nazwa kampanii** — zawiera słowo "brand" (case-insensitive). Najsilniejszy sygnał.
2. **Typ kampanii** — Brand to ZAWSZE kampania Search. PMax, Shopping, DG, Display — to nie kampanie brandowe.
3. **Współczynnik konwersji** — Brand mają najwyższy Conv.Rate i ROAS na koncie. Jeśli kampania Search ma ROAS 3-10x wyższy niż inne — silny sygnał Brand.
4. **Słowa kluczowe** — pasują do nazwy domeny, nazwy sklepu lub nazwy marki.

**Algorytm:**
- Nazwa zawiera "brand" + typ = Search → **Brand** (pewność wysoka)
- Typ = Search + ROAS >3x średniej + keywords = nazwa domeny → **Brand** (pewność wysoka)
- Tylko nazwa zawiera "brand" ale typ ≠ Search → **nie klasyfikuj jako Brand**

**Kampanie Brand zawsze mają wysoki ROAS** — nie chwal ich za sam ROAS. Zamiast tego:
- Porównuj brand period-over-period (m/m, YoY) — ruch brandowy rośnie czy spada?
- Spadek ruchu brandowego = poważny sygnał ostrzegawczy
- Metryki do śledzenia: kliknięcia, impressions, IS (impression share), koszt. Nie ROAS.
- Benchmark: brand IS powinien być >90%. Poniżej = konkurencja licytuje na Twój brand

## 3. Bid strategy

### Matryca decyzyjna

| Strategia | Cel | Wymagania | Kiedy stosować |
|---|---|---|---|
| **Manual CPC** | Pełna kontrola stawek | Czas na optymalizację | Nowe kampanie, testowanie, start |
| **Maximize Conv. Value** | Maksymalizacja wartości w budżecie | Min. 15 konwersji + tracking wartości | E-commerce po zebraniu danych z Manual CPC |
| **Maximize Conversions** | Maksymalizacja konwersji w budżecie | Min. 15 konwersji | Lead gen po zebraniu danych z Manual CPC |
| **Target ROAS** | Kontrola zwrotu z reklam | Min. 50 konwersji/msc + tracking wartości | E-commerce z historią konwersji |
| **Target CPA** | Kontrola kosztu konwersji | Min. 30-50 konwersji/msc | Lead gen, stabilne konwersje |
| **Target Impression Share** | Kontrola widoczności | — | Kampanie brandowe (ZAWSZE) |

**Usunięte strategie:**
- Enhanced CPC (eCPC) — **nie istnieje**, Google usunął tę opcję
- Maximize Clicks — **unikaj** (generuje najwięcej kliknięć o najniższej jakości)

### Ścieżka migracji strategii

**E-commerce:**
1. Manual CPC → Maximize Conv. Value (po 15+ konwersjach) → Target ROAS (po 50+ konwersjach)

**Lead gen:**
1. Manual CPC → Maximize Conversions (po 15+ konwersjach) → Target CPA (po 30-50 konwersjach)

**Brand:**
- Zawsze Target Impression Share. Brand max 10% całościowej inwestycji.

**Zasady:**
- Sugeruj TYLKO przeskok na wyższy optymalizator — nigdy nie rekomenduj obniżania
- Zmiana ROAS: 10-20% co 60-90 konwersji
- Po przerwie w kampanii obniż optymalizator — kampania ma "czkawkę" przy ponownym rozruchu
- Jeśli kampania nie chce ruszyć → Manual CPC i lekko podbij stawki

### Pułapki bid strategy
- Target CPA/ROAS z za agresywnym targetem → kampania przestaje wydawać
- Maximize Conversions bez ścisłego budżetu → niekontrolowane wydatki
- Zmiana strategii = learning period (7–14 dni) — nie zmieniaj targetów w tym czasie

### Diagnostyka bid strategy

Przy każdej analizie kampanii **ZAWSZE sprawdź**:
1. **Jaka strategia** (`campaign.bidding_strategy_type`)
2. **Czy ma ustawiony cel** (target_roas / target_cpa) — i czy to celowe
3. **Faktyczny ROAS/CPA** z ostatnich 30 dni vs cel (jeśli ustawiony)
4. **Potencjał kampanii** — IS, LostRank, trend wydatków, wolumen konwersji

#### Maximize Conversion Value / Maximize Conversions BEZ celu

Brak target ROAS/CPA **nie jest automatycznie problemem**. Może być świadoma decyzja:
- Zbieranie danych — nowa kampania potrzebuje konwersji do nauki
- Maksymalizacja widoczności — świadome ryzyko większych wydatków
- Testowanie — ile algorytm wygeneruje bez ograniczeń

#### Kiedy REKOMENDOWAĆ ustawienie celu

Nie mów "ustaw cel" — przeprowadź diagnostykę:
1. Aktualny ROAS/CPA — jaki zwrot?
2. Potencjał — IS, LostRank
3. Trend — ROAS rośnie czy spada?
4. Ryzyko — ROAS < 200% przy braku celu = brak mechanizmu obronnego
5. Kontekst produktu — zapytaj o specyfikę

## 4. Budżety

### Kalkulacja dziennego budżetu
- Google może wydać do 2x dziennego budżetu w danym dniu (ale miesięczny limit = 30.4 × dzienny)
- Budżet startowy nowej kampanii = 30% średnich dziennych wydatków per kampania na koncie
- Formuła: `daily_budget = daily_avg_cost / campaigns_count * 0.3`

### Shared vs. Dedicated budżety
- **Dedicated (domyślne)**: osobny budżet per kampania — pełna kontrola
- **Shared**: wspólny budżet dla grupy kampanii — Google sam alokuje
- Shared ma sens gdy: kampanie mają ten sam cel i podobny ROAS/CPA

### Pacing
- "Standard" (domyślne) — równomierny rozkład w ciągu dnia
- "Accelerated" (niedostępne dla Search) — wydaje jak najszybciej
- Jeśli budżet wyczerpuje się do 14:00 → kampania traci wieczorny ruch → podnieś budżet lub zawęź targeting

## 5. Skalowanie kampanii

### Zasady bezpiecznego skalowania
- **Bezpieczne tempo: 10-20% miesięcznie (m/m)** — większe skoki destabilizują Smart Bidding
- Przy akcjach promocyjnych można skalować mocniej
- Po każdej zmianie: monitoring 3 dni zanim ocenisz wyniki
- Nie zmieniaj budżetu i strategii jednocześnie — jeden czynnik naraz
- Formuła: Target budget = Current spend / (1 - IS_lost_budget) — używaj TYLKO utraty z powodu budżetu

### Progi skalowania
| Sygnał | Akcja |
|---|---|
| ROAS > cel + 30%, IS limited by budget > 10% | Podnieś budżet +15–20% |
| CPA < cel, Conv.Rate stabilny, IS limited > 20% | Podnieś budżet +10–15% |
| ROAS/CPA w celu, IS limited < 5% | Budżet ok — szukaj nowych keywords |
| ROAS/CPA pogarsza się po podwyżce | Cofnij do poprzedniego budżetu, poczekaj tydzień |

### Skalowanie przez ekspansję
1. Nowe grupy reklam z pokrewnymi frazami
2. Nowe kampanie na nowe segmenty produktów
3. Rozszerzenie lokalizacji (ale monitoruj CPA per region)
4. Dodanie broad match do fraz z dobrym exact match performance

## 6. Sezonowość

### Przygotowanie na szczyt sezonu
1. **4–6 tygodni przed**: zwiększ budżet o 10–15% co tydzień — daj Smart Bidding czas na adaptację
2. **2 tygodnie przed**: przygotuj nowe kreacje (RSA, assety) związane z sezonem
3. **W szczycie**: nie zmieniaj strategii — pozwól algorytmom pracować. Podnoś budżet jeśli IS limited
4. **Po szczycie**: stopniowo obniżaj budżet (10–15%/tydzień), nie ucinaj nagle

### Typowe sezony (e-commerce PL)
- Styczeń: wyprzedaże zimowe
- Marzec-Kwiecień: wiosna, Wielkanoc
- Maj-Czerwiec: Dzień Matki, Dzień Ojca, Dzień Dziecka
- Sierpień-Wrzesień: back to school
- Listopad: Black Friday / Cyber Monday (największy peak)
- Grudzień: święta Bożego Narodzenia


## 7. Prezentacja danych

- **ZAWSZE prezentuj w tabelkach** z wartością konwersji (conv_value)
- **Nad każdą tabelką z danymi** napisz: *"Dane używają konwersji i wartości konwersji wg czasu konwersji (by conversion time)."*
- **ROAS** — format procentowy (551% nie 5.51x). Pisz "Conv.Rate" nie "CR"
- **NIE pokazuj aliasów** użytkownikom — pokazuj nazwę konta
- **NIE pokazuj waluty** w tabeli kont
