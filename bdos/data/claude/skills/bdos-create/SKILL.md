---
description: Tworzenie kampanii, reklam, słów kluczowych, grup reklam, RSA, PMax, Shopping
---

Tworzenie kampanii, reklam, słów kluczowych i innych elementów na koncie Google Ads.

## KROK 0 — Przeczytaj dokumentację API (OBOWIĄZKOWE)

**ZANIM napiszesz jakiekolwiek zapytanie lub mutację**, przeczytaj `bdos/data/knowledge-scripts.md`. Znajdziesz tam:
- Sygnaturę `engine.execute()` i `client.mutate()` z parametrami
- Atrybuty obiektów (`Account`, `QueryResult`, `BdosContext`)
- Listę encji SCHEMA z obsługiwanymi polami i filtrami
- Enumy mutacji (match_type, shared_set type, resource names)
- Pułapki GAQL i mutacji

**NIE ZGADUJ** nazw atrybutów, parametrów, enumów ani pól — sprawdź w dokumentacji. Każdy błąd = dodatkowe zapytanie do API + strata czasu.

Dodatkowo:
- **Przy pisaniu reklam (RSA, Demand Gen, PMax assety) przeczytaj knowledge-copywriting.md** — AIDA, tone of voice, benefit-heavy, rozkład nagłówków, Demand Gen hooks, PMax modularność.
- **Przy PMax/Shopping przeczytaj knowledge-pmax-shopping.md** — kolejność startowa, feed-only, struktura, feed, bidding.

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
```

## RSA (Responsive Search Ads)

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

### Kolejność tworzenia

1. **Budżet** — `CampaignBudgetService.mutate` (ZAWSZE `explicitly_shared=False`)
2. **Kampania** — `CampaignService.mutate`: `advertising_channel_type = PERFORMANCE_MAX`, `shopping_setting.merchant_id` + `feed_label`, `status = PAUSED`, **`contains_eu_political_advertising = 3`** (WYMAGANE!)
3. **Asset group** — `AssetGroupService.mutate` (bez assetów = feed-only)
4. **Listing group filters** — `GoogleAdsService.Mutate` z `MutateOperation` (atomowa operacja)

Listing group filters — pattern i pułapki → patrz knowledge-scripts.md → Mutacje → Listing group filters

## Ważne

- **NIGDY nie usuwaj istniejących elementów** — wstrzymaj (PAUSED) zamiast usuwać
- **Zawsze dry-run** — pokaż co zostanie stworzone PRZED wykonaniem
- **Etykieta BDOS:DD.MM** — dodaj do każdej stworzonej/zmodyfikowanej kampanii
