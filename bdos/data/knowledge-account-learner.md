# Wiedza ekspercka — Account Learner

## Co robi Account Learner

Prosty log akcji per konto. Zapisuje co i kiedy było robione, generuje checklist czego jeszcze nie sprawdzano.

**Nie** rozpoznaje wzorców, **nie** wyciąga progów, **nie** uczy się stylu użytkownika. To lista kontrolna, nie AI.

## API

### Zapis akcji (po każdej analizie/operacji)

```python
ctx.account_learner.record(
    ctx.account.id,
    action_type="diagnose",        # typ akcji
    entity_type="campaigns",       # opcjonalnie
    entity_name="Brand kampania",  # opcjonalnie
    detail={"findings": 5, "high": 2, "days": 30},
    metrics={"cost": 1500, "roas": 450},
)
```

### Kontekst konta (przed analizą — ZAWSZE)

```python
context = ctx.account_learner.get_account_context(ctx.account.id)
```

Zwraca tekst z:
1. **Liczniki akcji (30 dni)** — co i ile razy robiono
2. **Daty ostatnich analiz** — kiedy ostatnio sprawdzano dany typ
3. **Sugestie** — analizy dawno nie robione (>14 dni) lub nigdy nie próbowane

### Typy akcji

**Analizy**: `diagnose`, `query`, `analyze_search_terms`, `analyze_geo`, `analyze_quality_score`, `analyze_rsa`, `analyze_competitors`, `analyze_bid_strategy`, `analyze_budget_pacing`, `analyze_device`, `analyze_schedule`, `analyze_audience`, `analyze_pricing`

**Optymalizacje**: `optimize_budget`, `optimize_pause`, `optimize_enable`, `optimize_negatives`, `optimize_bid`, `optimize_rsa`

## Core Learner — uczenie się z błędów API

Osobny system (nie per konto, globalny). Zapisuje wzorce błędów API i ich rozwiązania:

- `ctx.core_learner.record(pattern="...", message="...", fix="...")` — zapisz nowy wzorzec
- `ctx.core_learner.match("tekst błędu")` — sprawdź czy znany
- Przy starcie seeduje pre-zdefiniowane wzorce (GAQL, encoding, obiekty)
