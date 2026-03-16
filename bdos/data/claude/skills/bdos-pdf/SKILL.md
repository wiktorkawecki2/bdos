---
description: Generator PDF z danych Google Ads — raporty kampanii, diagnostyka, search terms, porównania
---

Generuj profesjonalne PDF-y z danych kont Google Ads — raporty na spotkania, podsumowania, diagnostyka.

## Typy raportów

| Typ | Źródło danych | Sekcje w PDF |
|-----|---------------|--------------|
| **Raport kampanii** | `engine.execute(entity="campaigns")` | KPI, tabela kampanii, top/bottom performers |
| **Diagnostyka** | `RuleEngine(engine).run(account, days)` | Podsumowanie, findings HIGH→LOW, rekomendacje |
| **Search terms** | `engine.execute(entity="search_terms")` | Top konwertujące, marnujące budżet, do wykluczenia |
| **Porównanie okresów** | 2x campaigns (current vs previous) | Tabela zmian z %, trend, wnioski |
| **Dowolne dane** | cokolwiek z engine | Użytkownik mówi co chce — buduj odpowiedni PDF |

## Procedura generowania PDF

### 1. Załaduj konto i kontekst

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
account = ctx.account
currency = account.currency
```

Jeśli użytkownik nie podał konta — pokaż listę kont i zapytaj.

**Kontekst konta — uwzględnij w raporcie:**
- **Target ROAS/CPA** → dodaj do sekcji KPI odniesienie do celu (np. "CPA: 15 PLN (cel: 12 PLN)")
- **Reguły** → jeśli raport diagnostyczny, pokaż które kampanie przekraczają progi reguł
- **Preferencje** → w rekomendacjach respektuj zasady klienta (np. nie rekomenduj broad match jeśli klient tego nie chce)
- **Sezonowość** → dodaj sekcję "Sezonowość" z insightami z `get_seasonality_insights()`. **NIGDY nie wstawiaj surowych indeksów** do PDF — używaj komunikatów z insightów (np. "W 2025 marzec był 6. najlepszym miesiącem")

```python
if account.profile and account.profile.seasonality:
    from bdos.core.onboarding import get_seasonality_insights
    ly = account.profile.last_year_monthly if hasattr(account.profile, 'last_year_monthly') else {}
    insights = get_seasonality_insights(account.profile.seasonality, last_year_monthly=ly)
    # Dodaj do PDF jako sekcję "Sezonowość" z bullet_list([ins.message for ins in insights])
```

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

def fmt(val):
    """Formatuj liczbę: bez .0 dla całkowitych."""
    if val == int(val):
        return f"{int(val):,}".replace(",", " ")
    return f"{val:,.1f}".replace(",", " ")

# Przygotuj sekcje
sections = [
    {"type": "text", "content": f"Raport za ostatnie 30 dni. Waluta: {currency}."},
    {
        "heading": "Podsumowanie KPI",
        "level": 2,
        "type": "bullets",
        "items": [
            f"**Wydatki:** {total_cost:,.2f} {currency}",
            f"**Konwersje:** {fmt(total_conv)}",
            f"**Wartość konwersji:** {total_value:,.2f} {currency}",
            f"**ROAS:** {roas:.0f}%",
        ],
    },
    {
        "heading": "Kampanie",
        "level": 2,
        "type": "table",
        "headers": ["Kampania", "Kliknięcia", "Koszt", "Konwersje", "Wartość konwersji", "ROAS"],
        "rows": [
            [r["name"], fmt(r.get("clicks",0)),
             f'{r.get("cost",0):,.2f} {currency}',
             fmt(r.get("conversions",0)),
             f'{r.get("conv_value",0):,.2f} {currency}',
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
    f"**Wydatki:** {total_cost:,.2f} {currency}",
    f"**Konwersje:** {fmt(total_conv)}",
    f"**ROAS:** {roas:.0f}%",
])

pdf.heading("Kampanie", level=2)
pdf.table(
    headers=["Kampania", "Kliknięcia", "Koszt", "Konwersje", "Wartość konwersji", "ROAS"],
    rows=[[r["name"], fmt(r["clicks"]),
           f'{r["cost"]:,.2f} {currency}', fmt(r["conversions"]),
           f'{r["conv_value"]:,.2f} {currency}', f'{r["roas"]:.0f}%']
          for r in data],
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

### Polskie nazwy kolumn — OBOWIĄZKOWE

**ZAWSZE pełne polskie nazwy** — bez skrótów, bez angielskiego:

| Dobrze | Źle |
|--------|-----|
| Kliknięcia | Klik., Clicks |
| Konwersje | Conv., Conv |
| Wartość konwersji | Value, Wartość, Wartosc |
| Koszt | Cost |
| Wyświetlenia | Impr., Impressions |

**Polskie znaki obowiązkowe** — `Wartość` nie `Wartosc`, `Wyświetlenia` nie `Wysw.`.

### Formatowanie liczb — OBOWIĄZKOWE

**Liczby całkowite bez `.0`:** Jeśli metryka jest liczbą całkowitą (np. 2, 15, 0) — wyświetlaj BEZ części dziesiętnej. Dotyczy: kliknięcia, konwersje (gdy całkowite), impressions.

```python
def fmt(val):
    """Formatuj liczbę: 2 → '2', 2.5 → '2.5', 0.0 → '0'."""
    if val == int(val):
        return f"{int(val):,}".replace(",", " ")
    return f"{val:,.1f}".replace(",", " ")
```

**Waluta przy kosztach i wartościach:** Koszt i wartość konwersji ZAWSZE z symbolem waluty. Pobierz walutę z `account.currency`.

```python
currency = account.currency  # np. "PLN", "EUR"
# Koszt:    f"{cost:,.2f} {currency}"   → "3 584.65 PLN"
# Wartość:  f"{value:,.2f} {currency}"  → "37 028.67 PLN"
# ROAS:     f"{roas:.0f}%"              → "1033%" (bez waluty)
# Kliknięcia: fmt(clicks)              → "2 923" (bez waluty)
# Konwersje:  fmt(conv)                → "18" nie "18.0"
```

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

## Branding — logo i kolory agencji w PDF

Raporty PDF mogą mieć branding agencji zamiast domyślnego stylu BDOS.

### Ustawienie brandingu z URL

Gdy użytkownik mówi **"Ustaw branding z https://agencja.pl"**:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.integrations.branding import scrape_branding

result = scrape_branding("https://agencja.pl")
print("Branding ustawiony:")
for k, v in result.items():
    print(f"  {k}: {v}")
```

Scraper pobiera:
- **Logo** — apple-touch-icon, favicon, og:image (w tej kolejności) → `my/assets/logo.png`
- **Kolor** — theme-color, CSS --primary-color/--brand-color → hex
- **Nazwa** — og:site_name, `<title>`

Wynik zapisany w `my/branding.yaml`. Każdy kolejny PDF automatycznie go użyje.

### Reset brandingu

Gdy użytkownik mówi **"Zresetuj branding"** lub **"Domyślny styl PDF"**:

```python
from bdos.integrations.branding import reset_branding
reset_branding()
print("Branding zresetowany — PDF wraca do domyślnego stylu BDOS.")
```

### Ręczna konfiguracja

Użytkownik może ręcznie edytować `my/branding.yaml`:

```yaml
company_name: "Nazwa Agencji"
logo: my/assets/logo.png
primary_color: "#FF5733"
source_url: "https://agencja.pl"
```

- **company_name** — wyświetlana w nagłówku i stopce PDF (zamiast "BDOS AI")
- **logo** — ścieżka względna od root projektu. Obsługiwane: PNG, JPG
- **primary_color** — hex kolor → nagłówki tabel, pasek akcentowy, bullet points, linie H1

### Co się zmienia w PDF z brandingiem

| Element | Bez brandingu | Z brandingiem |
|---------|---------------|---------------|
| Pasek na górze | Niebieski (#00529B) | Kolor agencji |
| Nagłówek | "BDOS AI \| tytuł" | "Nazwa Agencji \| tytuł" |
| Logo | Brak | Logo agencji po lewej |
| Nagłówki tabel | Niebieski | Kolor agencji |
| Bullet points | Niebieski | Kolor agencji |
| Linie H1 | Niebieskie | Kolor agencji |
| Blockquote pasek | Niebieski | Kolor agencji |
| Stopka | "BDOS AI \| strona N" | "Nazwa Agencji \| strona N" |

## Uwagi

- **Polskie znaki** — obsługiwane (Segoe UI / Arial / DejaVu Sans)
- **Długie tabele** — BdosPdf automatycznie łamie strony
- **`generate_report()`** buduje cały PDF z listy sekcji — wygodny shortcut
- **Bezpośredni BdosPdf** daje pełną kontrolę nad layoutem
- **Nie generuj PDF-ów z danymi wrażliwymi** (hasła, tokeny) — PDF może trafić do osób trzecich
