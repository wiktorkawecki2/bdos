# Wiedza ekspercka — System uczenia się konta (Account Learner)

## Jak działa Account Learner

Account Learner zapisuje każdą akcję na koncie i wyciąga z nich wzorce. Im więcej pracujesz z kontem, tym lepsze sugestie i kontekst dostajesz.

**WAŻNE**: To NIE jest ML. To heurystyki oparte na historii — wzorce powtarzających się akcji, progi skuteczności, luki w analizie.

## Co Account Learner zapisuje

Każda akcja = wpis w `account_actions`:
- **action_type**: typ akcji (diagnose, query, analyze_*, optimize_*)
- **entity_type/entity_name**: na czym działałeś (campaign, keyword, ad_group)
- **detail**: szczegóły (ile findingów, jakie filtry)
- **metrics**: metryki w momencie akcji (koszt, ROAS, CPA)
- **context**: kontekst (dlaczego ta akcja, co zaobserwowano)

### Typy akcji do zapisywania

**Analizy**: `diagnose`, `query`, `analyze_search_terms`, `analyze_geo`, `analyze_quality_score`, `analyze_rsa`, `analyze_competitors`, `analyze_bid_strategy`, `analyze_budget_pacing`, `analyze_device`, `analyze_schedule`, `analyze_audience`, `analyze_pricing`

**Optymalizacje**: `optimize_budget`, `optimize_pause`, `optimize_enable`, `optimize_negatives`, `optimize_bid`, `optimize_rsa`

## Kiedy CZYTAĆ kontekst Account Learnera

**PRZED każdą analizą konta** — ZAWSZE:

```python
from bdos import connect
ctx = connect("alias")
context = ctx.account_learner.get_account_context(ctx.account.id)
print(context)
```

Kontekst zawiera:
1. **Liczniki akcji (ostatnie 30 dni)** — co i ile razy robiono
2. **Daty ostatnich analiz** — co dawno nie sprawdzane (>14 dni = sugestia)
3. **Wykryte wzorce** — powtarzające się sekwencje 3+ akcji (np. "diagnoza → frazy → wykluczenia")
4. **Progi skuteczności** — średni/min/max CPA/ROAS z optymalizacji (co użytkownik akceptuje)
5. **Sugestie** — co sprawdzić, czego nie próbowano, follow-upy

## Kiedy PISAĆ do Account Learnera

**PO każdej akcji na koncie** — ZAWSZE:

```python
ctx.account_learner.record(
    ctx.account.id,
    action_type="diagnose",        # typ akcji
    entity_type="campaigns",       # opcjonalnie
    entity_name="Brand kampania",  # opcjonalnie
    detail={"findings": 5, "high": 2, "days": 30},
    metrics={"cost": 1500, "roas": 450},
    context={"reason": "rutynowa diagnoza"},
)
```

**PERIODYCZNIE** (raz na sesję):

```python
ctx.account_learner.build_insights(ctx.account.id)  # przelicz wzorce
```

## Jak Account Learner generuje sugestie

1. **Periodyczne przeglądy** — analiza nie robiona >14 dni → sugeruj
2. **Nowe możliwości** — typy analiz nigdy nie próbowane → sugeruj z niskim priorytetem
3. **Follow-upy** — 3-10 dni po optymalizacji → sprawdź efekt
4. **Wzorce** — sekwencje akcji powtarzające się 3+ razy → rozpoznany workflow
5. **Progi** — z historii optymalizacji wyciąga progi CPA/ROAS które użytkownik akceptuje

## Dlaczego to ważne

Bez Account Learnera każda sesja Claude zaczyna od zera. Z Account Learnerem:
- Claude wie co było sprawdzane i kiedy
- Wie jakie progi użytkownik akceptuje na tym koncie
- Sugeruje co sprawdzić (nie powtarza tego co zrobione dzień temu)
- Rozpoznaje workflow użytkownika i proponuje następny krok

## Core Learner — uczenie się z błędów API

Oprócz Account Learnera (per konto) istnieje **Core Learner** — globalny system uczenia się z błędów API.

Core Learner automatycznie:
- Zapisuje wzorce błędów API i ich rozwiązania (`ctx.core_learner.record(...)`)
- Sprawdza czy błąd pasuje do znanego wzorca (`ctx.core_learner.match(...)`)
- Przy starcie seeduje pre-zdefiniowane wzorce (GAQL, encoding, obiekty)

Dzięki temu system uczy się z każdego błędu — im więcej pracujesz, tym mniej crashów.
