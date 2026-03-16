---
description: Tworzenie kampanii, reklam, słów kluczowych, grup reklam, RSA, PMax, Shopping
---

Tworzenie kampanii, reklam, słów kluczowych i innych elementów na koncie Google Ads.

## Wymagana wiedza

- **Mutacje**: ZAWSZE przez `bdos.core.mutations` — pełna lista w CLAUDE.md ściągawka API
- **Dane**: `engine.execute()` — CLAUDE.md ściągawka API
- **Pisanie reklam**: knowledge-copywriting.md (AIDA, tone of voice, nagłówki, Demand Gen)
- **PMax/Shopping**: knowledge-pmax-shopping.md (kolejność startowa, feed-only, struktura, **§ 17 checklist przed startem**)

## Konta w systemie

Uruchom skrypt żeby pobrać listę kont:
```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos.core.registry import Registry
accs = Registry().all()
for a in accs:
    print(f"- {a.name} (alias: {a.alias})")
if not accs:
    print("Brak kont w systemie")
```

Zapytaj użytkownika które konto i co chce stworzyć (pokaż **nazwy** kont, NIE aliasy).

## Użycie

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect("alias-konta")
account = ctx.account
```

## Kontekst konta — OBOWIĄZKOWY przed tworzeniem

**ZAWSZE sprawdź przed jakąkolwiek mutacją:**

```python
# Preferencje — stałe zasady klienta, MUSISZ respektować
if account.profile.preferences:
    print(f"Preferencje: {account.profile.preferences}")
# Target — odnieś ustawienia nowej kampanii do celu konta
if account.profile.target_cpa:
    print(f"Target CPA: {account.profile.target_cpa}")
if account.profile.target_roas:
    print(f"Target ROAS: {account.profile.target_roas}")
# Sezonowość — wpływa na rekomendacje budżetu startowego i biddingu
if account.profile.seasonality:
    from bdos.core.onboarding import get_seasonality_insights
    ly = account.profile.last_year_monthly if hasattr(account.profile, 'last_year_monthly') else {}
    insights = get_seasonality_insights(account.profile.seasonality, last_year_monthly=ly)
```

**Jak uwzględniać:**
- Preferencja "nie chce broad match" → **nie proponuj broad match**, nawet jeśli normalnie byś zaproponował
- Preferencja "budżet max X na PMax" → nie twórz PMax z budżetem powyżej limitu
- W szczycie sezonowym → wyższy budżet startowy (popyt rośnie). W dołku → niższy budżet
- Target CPA/ROAS konta → ustaw cele nowej kampanii odpowiednio

## RSA (Responsive Search Ads)

### Uruchamianie skryptów z tekstem reklam — HEREDOC

**ZAWSZE używaj heredoc** do skryptów tworzących/edytujących reklamy:
```bash
<ścieżka_python> << 'PYEOF'
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
from bdos.core.mutations import create_rsa
ctx = connect("alias")
result = create_rsa(ctx, campaign="...", ad_group="...",
    headlines=["Kup Teraz!", "Sprawdź Ofertę!"],
    descriptions=["Zamów Online z Dostawą. Zwrot 30 Dni!"],
    final_url="https://example.com", dry_run=True)
print(result)
PYEOF
```
**NIE używaj `python -c "..."`** do skryptów z tekstem reklam — `!` w bash double quotes powoduje generowanie `/!` zamiast `!` (np. `Kup Teraz/!`).

### Dodawanie RSA do kampanii z wieloma ad groups — SPRAWDŹ STRUKTURĘ

**Przed dodaniem RSA** sprawdź ile ad groups ma kampania i do których reklama powinna trafić:

1. Pobierz listę ad groups kampanii
2. Pokaż użytkownikowi strukturę: nazwy ad groups + które pasują do treści reklamy
3. **Zaproponuj dodanie do WSZYSTKICH pasujących ad groups**, nie tylko jednej
4. Po zatwierdzeniu — wywołaj `create_rsa()` w pętli per ad group

**Typowy błąd**: kampania z wieloma ad groups tematycznymi (np. 30+ grup: drzwi, podłogi, łazienki). Reklama promocyjna dotycząca jednej kategorii powinna trafić do WSZYSTKICH ad groups tej kategorii, nie tylko do jednej.

```python
# Sprawdź ad groups przed dodaniem RSA
rows = ctx.client.query(f"""
    SELECT ad_group.name, ad_group.id, ad_group.status
    FROM ad_group
    WHERE campaign.id = {campaign_id}
    AND ad_group.status = ENABLED
""")
for r in rows:
    print(f"  {r['ad_group_name']} (id:{r['ad_group_id']})")
```

### Nagłówki (headlines)
- Max 15 nagłówków, min 3 wymagane (rekomendacja: 10–15)
- **Max 30 znaków per nagłówek** — POLICZ znaki przed wysłaniem!
- Zawsze Title Case — wielkie litery na początku słów, poza spójnikami ("i", "w", "na", "z", "do", "od", "ze", "o", "po", "dla")
- Zawsze polskie znaki (ą, ę, ć, ź, ż, ó, ł, ś, ń)
- Unikaj powtórzeń treści między nagłówkami — Google wybiera 3 jednocześnie

### Opisy (descriptions)
- **ZAWSZE 4 opisy** — Google wymaga min 2, ale 4 to optimum dla Ad Strength
- **Max 90 znaków per opis** — POLICZ znaki przed wysłaniem! Za długi opis = błąd "Too long" i crash
- Każdy opis powinien mówić o innym aspekcie oferty
- Title Case jak w nagłówkach

### Czego NIE pisać
- NIE pisz o dostawie, kosztach wysyłki, cenach — zbyt zmienne
- NIE pisz o konkretnych promocjach z datą
- NIE przypinaj (pin) nagłówków/opisów — ogranicza optymalizację Google'a

### Przed napisaniem treści
1. **Przeczytaj knowledge-copywriting.md** — zasady AIDA, tone of voice, rozkład nagłówków, hierarchia benefitów
2. **Sprawdź landing page** — treść reklamy musi odpowiadać stronie docelowej
3. **Sprawdź istniejące RSA** w tej grupie reklam — nie duplikuj przekazu
4. **Sprawdź assety PMax** na koncie — spójny ton komunikacji
5. **Zbierz kontekst**: branżę, USP, cel konwersji, słowa kluczowe — nie pisz reklamy bez kontekstu

### Edycja istniejącej RSA
RSA da się edytować — użyj `AdService.MutateAds` z `FieldMask`. NIE usuwaj i nie twórz od nowa — to kasuje historię i Quality Score.

### Ad Strength
- "Poor" → dodaj więcej unikalnych nagłówków, zróżnicuj opisy
- "Average" → dodaj słowa kluczowe do nagłówków, różnicuj CTA
- "Good" / "Excellent" → nie zmieniaj bez powodu

### Liczenie znaków — PROGRAMOWO

**NIGDY nie licz znaków ręcznie.** Przed wysłaniem reklamy przez API, ZAWSZE waliduj w Pythonie:

```python
# Walidacja przed wysłaniem
for i, h in enumerate(headlines):
    assert len(h) <= 30, f"Nagłówek {i+1} za długi: '{h}' ({len(h)} zn.)"
for i, d in enumerate(descriptions):
    assert len(d) <= 90, f"Opis {i+1} za długi: '{d}' ({len(d)} zn.)"
```

Keyword Insertion `{KeyWord:Domyślny Tekst}` — licz znaki z domyślnym tekstem + nawiasy klamrowe (`{KeyWord:` = 9 zn. + tekst + `}` = 1 zn.).

### Prezentacja reklamy użytkownikowi

Przed wysłaniem przez API ZAWSZE pokaż użytkownikowi pełną reklamę w tabelce z licznikiem znaków:

```
| # | Nagłówek                       | Zn. |
|---|-------------------------------|-----|
| 1 | {KeyWord:Drzwi Wewnętrzne}    | 30  |
| 2 | Zamów Online z Dostawą         | 22  |
...
```

Czekaj na zatwierdzenie przed mutacją.

## Demand Gen — reklamy

Zasady pisania: **knowledge-copywriting.md** sekcja 6 (hook, obietnica, dowód, CTA).

Demand Gen walczy o uwagę, nie trafność — emocja + ciekawość ważniejsze niż słowa kluczowe. Geo targetowanie w Demand Gen jest na poziomie **ad group** (`ad_group_criterion` type=LOCATION), NIE campaign.

## PMax assety (z zasobami)

Zasady pisania: **knowledge-copywriting.md** sekcja 7 (modularność, limity).

Dla PMax feed-only (e-commerce) **NIE dodawaj assetów** — patrz sekcja "Kampanie PMax feed-only" poniżej oraz knowledge-pmax-shopping.md.

## Keywords (słowa kluczowe)

### Typy dopasowania
- **ZAWSZE twórz w exact match `[słowo]` + phrase match `"słowo"`** — para dla każdej frazy
- **Broad match** — ZAWSZE pytaj użytkownika przed dodaniem. Broad wymaga Smart Bidding i dużego budżetu

### Wykluczające (negative keywords)
- Dodawaj na poziomie kampanii lub grupy reklam, nie konta (chyba że uniwersalne)
- Frazy z wydatkami > 0 i 0 konwersji to kandydaci na negatywy
- Sprawdź search terms report przed dodaniem

## Tworzenie kampanii

**WYMAGANE pole przy KAŻDEJ kampanii:**
```python
campaign.contains_eu_political_advertising = 3  # DOES_NOT_CONTAIN — ENUM, nie boolean!
```
Bez tego → błąd `The required field was not present`.

### Budżet startowy
- 30% średnich dziennych wydatków per kampania na koncie

### Struktura
- 1 kampania = 1 cel / segment / produkt
- Nie mieszaj brand i generic w jednej kampanii
- Grupy reklam: 5–20 słów kluczowych per grupa, tematycznie spójne

## Rozszerzenia / Assety

- Sitelinks: zawsze min 4, unikalne strony docelowe
- Callouts: zawsze min 4, max 25 znaków, konkretne korzyści
- Nie dodawaj rozszerzeń z informacjami o cenach/dostawie

## Kampanie PMax feed-only (bez zasobów)

Feed-only = kampania PMax bez asset group assets. Tylko produkty z feeda.

**Przed startem** — przejdź checklist z knowledge-pmax-shopping.md § 17 (feed, GMC, konwersje, wykluczenia).

### Tworzenie — UŻYJ `create_pmax_feed_only()`

```python
from bdos.core.mutations import create_pmax_feed_only

result = create_pmax_feed_only(
    ctx,
    name="Nazwa kampanii",
    product_types=["rolety", "moskitiery"],  # product_type_l1 z feeda
    budget_daily=30,                          # PLN/dzień
    bidding="max_value",                      # lub "target_roas"
    target_roas=5.0,                          # tylko przy target_roas
    dry_run=True,                             # ZAWSZE najpierw dry_run
)
```

Funkcja automatycznie: tworzy budżet → kampanię → asset group → listing group filters z podziałem na product types + "everything else" excluded. merchant_id i final_url auto-detect z istniejących kampanii.

## Ważne

- **NIGDY nie usuwaj istniejących elementów** — wstrzymaj (PAUSED) zamiast usuwać
- **Zawsze dry-run** — pokaż co zostanie stworzone PRZED wykonaniem
- **Etykieta BDOS:DD.MM** — dodaj do każdej stworzonej/zmodyfikowanej kampanii
