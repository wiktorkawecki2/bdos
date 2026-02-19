# Wiedza ekspercka — Tworzenie reklam i zasobów

## RSA (Responsive Search Ads)

### Nagłówki (headlines)
- Max 15 nagłówków, min 3 wymagane (rekomendacja: 10–15)
- Max 30 znaków per nagłówek
- Zawsze Title Case — wielkie litery na początku słów, poza spójnikami ("i", "w", "na", "z", "do", "od", "ze", "o", "po", "dla")
- Zawsze polskie znaki (ą, ę, ć, ź, ż, ó, ł, ś, ń)
- Unikaj powtórzeń treści między nagłówkami — Google wybiera 3 jednocześnie

### Opisy (descriptions)
- **ZAWSZE 4 opisy** — Google wymaga min 2, ale 4 to optimum dla Ad Strength
- Max 90 znaków per opis
- Każdy opis powinien mówić o innym aspekcie oferty
- Title Case jak w nagłówkach

### Czego NIE pisać
- NIE pisz o dostawie, kosztach wysyłki, cenach — zbyt zmienne, szybko się dezaktualizują
- NIE pisz o konkretnych promocjach z datą — wymaga ciągłej aktualizacji
- NIE przypinaj (pin) nagłówków/opisów — ogranicza optymalizację Google'a

### Przed napisaniem treści
1. **Sprawdź landing page** — treść reklamy musi odpowiadać stronie docelowej
2. **Sprawdź istniejące RSA** w tej grupie reklam — nie duplikuj przekazu
3. **Sprawdź assety PMax** na koncie — spójny ton komunikacji

### Edycja istniejącej RSA
RSA da się edytować — użyj `AdService.MutateAds` z `FieldMask`. NIE usuwaj i nie twórz od nowa — to kasuje historię i Quality Score.

### Ad Strength
- "Poor" → dodaj więcej unikalnych nagłówków, zróżnicuj opisy
- "Average" → dodaj słowa kluczowe do nagłówków, różnicuj CTA
- "Good" / "Excellent" → nie zmieniaj bez powodu

## Keywords (słowa kluczowe)

### Typy dopasowania
- **ZAWSZE twórz w exact match `[słowo]` + phrase match `"słowo"`** — para dla każdej frazy
- **Broad match** — ZAWSZE pytaj użytkownika przed dodaniem. Broad wymaga Smart Bidding i dużego budżetu
- Broad match ma sens gdy: Smart Bidding aktywny, budżet > 2x vs. exact, wystarczający wolumen konwersji

### Wykluczające (negative keywords)
- Dodawaj na poziomie kampanii lub grupy reklam, nie konta (chyba że uniwersalne)
- Frazy z wydatkami > 0 i 0 konwersji to kandydaci na negatywy
- Sprawdź search terms report przed dodaniem — upewnij się że fraza nie konwertuje w innej kampanii

## Tworzenie kampanii

### Budżet startowy
- Oblicz 30% średnich dziennych wydatków per kampania na koncie
- `daily_budget = round(daily_avg_cost / campaigns_count * 0.3, 2)`
- ZAWSZE `explicitly_shared = False` — domyślnie API tworzy budżet współdzielony, co jest niebezpieczne
- Po utworzeniu nie da się zmienić `explicitly_shared` — trzeba nowy budżet i przepięcie

### EU Political Advertising
- `contains_eu_political_advertising = 3` (wartość enum DOES_NOT_CONTAIN) — to ENUM, nie boolean!
- Bez tego pola kampania może nie przejść walidacji

### Struktura
- 1 kampania = 1 cel / segment / produkt
- Nie mieszaj brand i generic w jednej kampanii
- Grupy reklam: 5–20 słów kluczowych per grupa, tematycznie spójne

## Rozszerzenia / Assety

### Kiedy dodawać
- Sitelinks: zawsze (min 4)
- Callouts: zawsze (min 4, max 10)
- Structured snippets: gdy pasują do branży
- Image assets: dla Search kampanii z wystarczającym CTR

### Zasady
- Sitelinks: unikalne strony docelowe, nie powtarzaj landing page z reklamy
- Callouts: krótkie (max 25 znaków), konkretne korzyści
- Nie dodawaj rozszerzeń z informacjami o cenach/dostawie (jak w RSA)

## Etykiety zmian — ZAWSZE proponuj

### Zasada
Przy **każdej** zmianie na koncie (edycja RSA, dodanie keywords, zmiana budżetów, nowe kampanie) — **ZAWSZE zaproponuj etykietę z datą**, np. `BIDZ:20.02` (format: BIDZ:DD.MM).

### Dlaczego
- Etykieta pozwala potem odfiltrować zmienione elementy i sprawdzić skuteczność
- `engine.changes_by_label("BIDZ:20.02")` pobiera historię zmian z Google Ads dla oznaczonych elementów
- Po 7–14 dniach można porównać metryki przed/po i ocenić efekt zmian
- Bez etykiety nie da się łatwo odróżnić co było zmieniane w ramach jednej sesji

### Workflow
1. Wykonaj zmiany (np. edycja reklam, dodanie słów kluczowych)
2. Utwórz etykietę `BIDZ:DD.MM` (data wdrożenia)
3. Przypisz etykietę do wszystkich zmienionych elementów
4. Po 7–14 dniach: `engine.changes_by_label("BIDZ:DD.MM")` + porównanie metryk

### Preferencja użytkownika
- **Domyślnie**: zawsze proponuj etykietę
- Jeśli użytkownik nie chce etykiet na danym koncie — zapisz to w regułach konta (`accounts.yaml`: `skip_labels: true`)

## GAQL — ograniczenia przy tworzeniu zapytań

- **GAQL nie obsługuje OR** — trzeba osobne zapytania i połączyć wyniki
- **GAQL nie obsługuje !=** — użyj `NOT IN` lub osobnych filtrów
- Pole użyte w WHERE musi być też w SELECT
