---
description: Generator PDF z danych Google Ads — raporty kampanii, diagnostyka, search terms, porównania
---

Generuj profesjonalne PDF-y z danych kont Google Ads — raporty na spotkania, podsumowania, diagnostyka.

## KROK 0 — Przeczytaj dokumentację (OBOWIĄZKOWE)

**ZANIM pobierzesz dane**, przeczytaj:
- `bdos/data/knowledge-scripts.md` — sygnatury `engine.execute()`, encje SCHEMA, pułapki GAQL
- `bdos/data/knowledge-domain.md` — zasady analizy, prezentacja danych, progi

## Typy raportów

| Typ | Źródło danych | Sekcje w PDF |
|-----|---------------|--------------|
| **Raport kampanii** | `engine.execute(entity="campaigns")` | KPI, tabela kampanii, top/bottom performers |
| **Diagnostyka** | `RuleEngine(engine).run(account, days)` | Podsumowanie, findings HIGH→LOW, rekomendacje |
| **Search terms** | `engine.execute(entity="search_terms")` | Top konwertujące, marnujące budżet, do wykluczenia |
| **Porównanie okresów** | 2x campaigns (current vs previous) | Tabela zmian z %, trend, wnioski |
| **Dowolne dane** | cokolwiek z engine | Użytkownik mówi co chce — buduj odpowiedni PDF |

## Procedura generowania PDF

### 1. Załaduj konto

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
account = ctx.account
currency = account.currency
```

Jeśli użytkownik nie podał konta — pokaż listę kont i zapytaj.

### 2. Pobierz dane

Używaj `engine.execute()` — NIGDY surowego GAQL. Konwersje by conversion time (engine obsługuje automatycznie).

**Raport kampanii:**
```python
result = ctx.engine.execute(entity="campaigns", days=30)
data = [r for r in result.data if r.get("cost", 0) > 0]
data.sort(key=lambda r: r.get("cost", 0), reverse=True)
```

**Diagnostyka:**
```python
from bdos.engine.rule_engine import RuleEngine
re = RuleEngine(engine=ctx.engine)
report = re.run(account, days=30)
```

**Search terms:**
```python
result = ctx.engine.execute(entity="search_terms", days=30)
data = [r for r in result.data if r.get("cost", 0) > 0]
```

### 3. Zbuduj PDF

**Sposób A — `generate_report()` (szybki, typowe raporty):**

```python
from bdos.integrations.pdf import generate_report

# Przygotuj sekcje
sections = [
    {"type": "text", "content": f"Raport za ostatnie 30 dni. Waluta: {currency}."},
    {
        "heading": "Podsumowanie KPI",
        "level": 2,
        "type": "bullets",
        "items": [
            f"**Wydatki:** {total_cost:.2f} {currency}",
            f"**Konwersje:** {total_conv:.0f}",
            f"**Wartość konwersji:** {total_value:.2f} {currency}",
            f"**ROAS:** {roas:.0f}%",
        ],
    },
    {
        "heading": "Kampanie",
        "level": 2,
        "type": "table",
        "headers": ["Kampania", "Kliknięcia", "Koszt", "Konwersje", "Wartość", "ROAS"],
        "rows": [
            [r["name"], str(r.get("clicks",0)), f'{r.get("cost",0):.2f}',
             f'{r.get("conversions",0):.1f}', f'{r.get("conv_value",0):.2f}',
             f'{r.get("roas",0):.0f}%']
            for r in data
        ],
    },
    {
        "heading": "Rekomendacje",
        "level": 2,
        "type": "note",
        "content": "Tu wpisz rekomendacje na podstawie danych...",
    },
]

path = generate_report(
    title=f"Raport kampanii — {account.name}",
    subtitle=f"Okres: ostatnie 30 dni | Waluta: {currency}",
    sections=sections,
)
print(f"PDF zapisany: {path}")
```

**Sposób B — bezpośredni `BdosPdf` (pełna kontrola):**

```python
from bdos.integrations.pdf import BdosPdf

pdf = BdosPdf(title=f"Raport — {account.name}")
pdf.add_page()

pdf.heading(f"Raport kampanii — {account.name}", level=1)
pdf.paragraph(f"Okres: ostatnie 30 dni. Waluta: {currency}.")

pdf.heading("Podsumowanie KPI", level=2)
pdf.bullet_list([
    f"**Wydatki:** {total_cost:.2f} {currency}",
    f"**Konwersje:** {total_conv:.0f}",
    f"**ROAS:** {roas:.0f}%",
])

pdf.heading("Kampanie", level=2)
pdf.table(
    headers=["Kampania", "Kliknięcia", "Koszt", "Konwersje", "Wartość", "ROAS"],
    rows=[[r["name"], str(r["clicks"]), ...] for r in data],
)

pdf.heading("Rekomendacje", level=2)
pdf.note("Tu rekomendacje...")

path = "raport.pdf"
pdf.save(path)
print(f"PDF: {path}")
```

### 4. Otwórz PDF

Po zapisaniu — otwórz plik:

```python
import subprocess, sys
if sys.platform == "win32":
    subprocess.Popen(["start", "", path], shell=True)
elif sys.platform == "darwin":
    subprocess.Popen(["open", path])
else:
    subprocess.Popen(["xdg-open", path])
```

## Zasady budowania raportu

1. **Tytuł** = nazwa konta + typ raportu + okres (np. "Raport kampanii — Sklep XYZ — 30 dni")
2. **Pierwsza sekcja** = podsumowanie KPI (3-5 bullet points z kluczowymi metrykami)
3. **Dane w tabelkach** — sortowane od największych wydatków
4. **Waluta** z `account.currency` — NIE zgaduj po nazwie konta
5. **Konwersje** by conversion time (engine obsługuje automatycznie)
6. **ROAS** jako procent (np. 551%)
7. **Conv.Rate** nie "CR" — pełne nazwy kolumn
8. **Rekomendacje** na końcu w `note()` — kluczowe wnioski i sugerowane działania
9. **Nazwa pliku** — `raport_{alias}_{YYYYMMDD}.pdf` lub custom od użytkownika

## Sekcje per typ raportu

### Raport kampanii
1. Podsumowanie KPI (cost, clicks, conv, value, ROAS)
2. Tabela kampanii (sortowane po koszcie)
3. Top 3 performers (najwyższy ROAS z min. wydatkiem)
4. Bottom 3 (najgorsze wyniki — kandydaci do optymalizacji)
5. Rekomendacje

### Diagnostyka
1. Podsumowanie (ile findings: HIGH/MEDIUM/LOW)
2. Findings HIGH — tabela z severity, kampania, problem
3. Findings MEDIUM
4. Findings LOW (opcjonalnie, jeśli mało)
5. Rekomendacje — priorytetyzowane działania

### Search terms
1. Podsumowanie (ile fraz, wydatki, konwersje)
2. Top konwertujące frazy (tabela)
3. Frazy marnujące budżet (wydatki > 0, konwersje = 0)
4. Sugerowane wykluczenia
5. Rekomendacje

### Porównanie okresów
1. Podsumowanie zmian (cost %, conv %, ROAS trend)
2. Tabela porównawcza kampanii (okres 1 vs okres 2, zmiana %)
3. Kampanie z największym wzrostem
4. Kampanie z największym spadkiem
5. Wnioski i rekomendacje

## Dostępne metody BdosPdf

| Metoda | Opis |
|--------|------|
| `heading(text, level=1)` | Nagłówek h1/h2/h3 |
| `paragraph(text)` | Akapit (obsługuje **bold**) |
| `table(headers, rows, col_widths=None)` | Tabela z kolorowym nagłówkiem |
| `bullet_list(items)` | Lista z bulletami |
| `numbered_list(items)` | Lista numerowana |
| `note(text)` | Blockquote z niebieskim paskiem |
| `code_block(text)` | Blok kodu |
| `from_markdown_string(text)` | Renderuj markdown jako PDF |
| `save(path)` | Zapisz PDF |

## Uwagi

- **Polskie znaki** — obsługiwane (Segoe UI / Arial / DejaVu Sans)
- **Długie tabele** — BdosPdf automatycznie łamie strony
- **`generate_report()`** buduje cały PDF z listy sekcji — wygodny shortcut
- **Bezpośredni BdosPdf** daje pełną kontrolę nad layoutem
- **Nie generuj PDF-ów z danymi wrażliwymi** (hasła, tokeny) — PDF może trafić do osób trzecich
