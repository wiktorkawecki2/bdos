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
Przy **każdej** zmianie na koncie (edycja RSA, dodanie keywords, zmiana budżetów, nowe kampanie) — **ZAWSZE zaproponuj etykietę z datą**, np. `BDOS:20.02` (format: BDOS:DD.MM).

### Dlaczego
- Etykieta pozwala potem odfiltrować zmienione elementy i sprawdzić skuteczność
- `engine.changes_by_label("BDOS:20.02")` pobiera historię zmian z Google Ads dla oznaczonych elementów
- Po 7–14 dniach można porównać metryki przed/po i ocenić efekt zmian
- Bez etykiety nie da się łatwo odróżnić co było zmieniane w ramach jednej sesji

### Workflow
1. Wykonaj zmiany (np. edycja reklam, dodanie słów kluczowych)
2. Utwórz etykietę `BDOS:DD.MM` (data wdrożenia)
3. Przypisz etykietę do wszystkich zmienionych elementów
4. Po 7–14 dniach: `engine.changes_by_label("BDOS:DD.MM")` + porównanie metryk

### Preferencja użytkownika
- **Domyślnie**: zawsze proponuj etykietę
- Jeśli użytkownik nie chce etykiet na danym koncie — zapisz to w regułach konta (`accounts.yaml`: `skip_labels: true`)

## Kampanie PMax feed-only (bez zasobów)

Feed-only = kampania PMax bez asset group assets (nagłówków, opisów, obrazków). Tylko produkty z feeda.

### Kolejność tworzenia

1. **Budżet** — `CampaignBudgetService.mutate` (ZAWSZE `explicitly_shared=False`)
2. **Kampania** — `CampaignService.mutate`:
   - `advertising_channel_type = PERFORMANCE_MAX`
   - `bidding_strategy_type` np. MAXIMIZE_CONVERSION_VALUE
   - `shopping_setting.merchant_id` + `shopping_setting.feed_label` (np. "PL")
   - `status = PAUSED` (włączyć ręcznie po weryfikacji)
3. **Asset group** — `AssetGroupService.mutate` (bez dodawania assetów = feed-only)
4. **Listing group filters** — `GoogleAdsService.Mutate` z `MutateOperation` (atomowa operacja)

### Listing group filters — kluczowe zasady

Filtrowanie produktów w asset group PMax. Wymagana struktura drzewiasta:

- **Root** = `SUBDIVISION` (node grupujący, `parent_listing_group_filter` pusty)
- **Dzieci** = `UNIT_INCLUDED` (z `case_value`, np. `product_item_id.value = "1234"`)
- **"Everything else"** = `UNIT_EXCLUDED` (z pustym `case_value` — ten sam wymiar co dzieci, ale bez wartości)

### Jak tworzyć listing group filters — GOTOWY PATTERN

```python
from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.asset_group_listing_group_filter_service import AssetGroupListingGroupFilterOperation
from google.ads.googleads.v23.resources.types.asset_group_listing_group_filter import (
    AssetGroupListingGroupFilter, ListingGroupFilterDimension
)

customer_id = "CUSTOMER_ID"
asset_group_id = "ASSET_GROUP_ID"
asset_group_rn = f"customers/{customer_id}/assetGroups/{asset_group_id}"

gads_client = ctx.client._client  # wewnętrzny GoogleAdsClient
google_ads_service = gads_client.get_service("GoogleAdsService")

# Temp resource names (ujemne ID po tyldzie)
root_rn = f"customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~-1"

# 1) Root SUBDIVISION
root_filter = AssetGroupListingGroupFilter()
root_filter.resource_name = root_rn
root_filter.asset_group = asset_group_rn
root_filter.type_ = 2   # SUBDIVISION
root_filter.listing_source = 2   # SHOPPING

root_op = AssetGroupListingGroupFilterOperation(create=root_filter)
ops = [MutateOperation(asset_group_listing_group_filter_operation=root_op)]

# 2) UNIT_INCLUDED per produkt
product_ids = ["1234", "5678"]
for i, pid in enumerate(product_ids):
    p_rn = f"customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~{-(i+2)}"
    dim = ListingGroupFilterDimension()
    dim.product_item_id = ListingGroupFilterDimension.ProductItemId(value=pid)

    p_filter = AssetGroupListingGroupFilter()
    p_filter.resource_name = p_rn
    p_filter.asset_group = asset_group_rn
    p_filter.type_ = 3  # UNIT_INCLUDED
    p_filter.listing_source = 2
    p_filter.parent_listing_group_filter = root_rn
    p_filter.case_value = dim

    p_op = AssetGroupListingGroupFilterOperation(create=p_filter)
    ops.append(MutateOperation(asset_group_listing_group_filter_operation=p_op))

# 3) Everything else — UNIT_EXCLUDED (wymiar bez wartości!)
ee_rn = f"customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~{-(len(product_ids)+2)}"
ee_dim = ListingGroupFilterDimension()
ee_dim.product_item_id = ListingGroupFilterDimension.ProductItemId()  # BEZ value!

ee_filter = AssetGroupListingGroupFilter()
ee_filter.resource_name = ee_rn
ee_filter.asset_group = asset_group_rn
ee_filter.type_ = 4  # UNIT_EXCLUDED
ee_filter.listing_source = 2
ee_filter.parent_listing_group_filter = root_rn
ee_filter.case_value = ee_dim

ee_op = AssetGroupListingGroupFilterOperation(create=ee_filter)
ops.append(MutateOperation(asset_group_listing_group_filter_operation=ee_op))

# WYŚLIJ — WSZYSTKIE operacje w jednym atomowym mutate
response = google_ads_service.mutate(customer_id=customer_id, mutate_operations=ops)
```

### Pułapki listing group filters
- **MUSZĄ być w jednej atomowej operacji** (`GoogleAdsService.Mutate`, NIE osobne wywołania)
- **Root SUBDIVISION MUSI mieć "everything else" child** — inaczej API odrzuci
- **"Everything else"** = ten sam wymiar (np. `product_item_id`) ale BEZ ustawionej wartości
- **Temp resource names**: format `{asset_group_id}~{ujemne_id}` — ujemne ID po tyldzie
- **Kolejność w ops**: root SUBDIVISION pierwszy, potem dzieci, na końcu everything-else
- **Wymiary**: `product_item_id`, `product_brand`, `product_category`, `product_type`, `product_channel`, `product_condition`, `product_custom_attribute`
- **Enum wartości**: `type_` = 2 (SUBDIVISION), 3 (UNIT_INCLUDED), 4 (UNIT_EXCLUDED); `listing_source` = 2 (SHOPPING)
- **Importy** — `ListingGroupFilterDimension` jest w module `asset_group_listing_group_filter`, NIE w `common.types`
- **`use_proto_plus=False`** w client.py — proto-plus typy nadal działają jako wrapper, ale pod spodem jest protobuf natywny

## GAQL — ograniczenia przy tworzeniu zapytań

- **GAQL nie obsługuje OR** — trzeba osobne zapytania i połączyć wyniki
- **GAQL nie obsługuje !=** — użyj `NOT IN` lub osobnych filtrów
- Pole użyte w WHERE musi być też w SELECT
