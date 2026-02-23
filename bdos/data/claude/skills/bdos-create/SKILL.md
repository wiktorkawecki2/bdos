---
description: Use when user wants to create campaigns, ads, keywords, ad groups, RSA, PMax, Shopping campaigns, or any new elements on a Google Ads account
---

Tworzenie kampanii, reklam, słów kluczowych i innych elementów na koncie Google Ads.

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
- NIE pisz o dostawie, kosztach wysyłki, cenach — zbyt zmienne
- NIE pisz o konkretnych promocjach z datą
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

### Wykluczające (negative keywords)
- Dodawaj na poziomie kampanii lub grupy reklam, nie konta (chyba że uniwersalne)
- Frazy z wydatkami > 0 i 0 konwersji to kandydaci na negatywy
- Sprawdź search terms report przed dodaniem

## Tworzenie kampanii

### Budżet startowy
- 30% średnich dziennych wydatków per kampania na koncie
- ZAWSZE `explicitly_shared = False` — domyślnie API tworzy budżet współdzielony!
- Po utworzeniu nie da się zmienić `explicitly_shared` — trzeba nowy budżet

### EU Political Advertising
- `contains_eu_political_advertising = 3` (enum DOES_NOT_CONTAIN) — to ENUM, nie boolean!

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
2. **Kampania** — `CampaignService.mutate`: `advertising_channel_type = PERFORMANCE_MAX`, `shopping_setting.merchant_id` + `feed_label`, `status = PAUSED`
3. **Asset group** — `AssetGroupService.mutate` (bez assetów = feed-only)
4. **Listing group filters** — `GoogleAdsService.Mutate` z `MutateOperation` (atomowa operacja)

### Listing group filters — kluczowe zasady

Struktura drzewiasta:
- **Root** = `SUBDIVISION` (node grupujący, `parent_listing_group_filter` pusty)
- **Dzieci** = `UNIT_INCLUDED` (z `case_value`, np. `product_item_id.value = "1234"`)
- **"Everything else"** = `UNIT_EXCLUDED` (ten sam wymiar ale BEZ wartości)

### Gotowy pattern — listing group filters

```python
from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.asset_group_listing_group_filter_service import AssetGroupListingGroupFilterOperation
from google.ads.googleads.v23.resources.types.asset_group_listing_group_filter import (
    AssetGroupListingGroupFilter, ListingGroupFilterDimension
)

customer_id = "CUSTOMER_ID"
asset_group_id = "ASSET_GROUP_ID"
asset_group_rn = f"customers/{customer_id}/assetGroups/{asset_group_id}"
gads_client = ctx.client._client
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
    ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=p_filter)))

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
ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=ee_filter)))

# WYŚLIJ — WSZYSTKIE operacje w jednym atomowym mutate
response = google_ads_service.mutate(customer_id=customer_id, mutate_operations=ops)
```

### Pułapki listing group filters
- **MUSZĄ być w jednej atomowej operacji** — NIE osobne wywołania
- **Root SUBDIVISION MUSI mieć "everything else" child**
- **"Everything else"** = ten sam wymiar ale BEZ wartości
- **Temp resource names**: format `{asset_group_id}~{ujemne_id}`
- **Importy** — `ListingGroupFilterDimension` jest w `asset_group_listing_group_filter`, NIE w `common.types`

### Standard Shopping vs PMax — RÓŻNE enumy!
- PMax: UNIT_INCLUDED (3) vs UNIT_EXCLUDED (4)
- Shopping: UNIT (3) zawsze, wykluczenie = `criterion.negative = True`
- Shopping NIE MA `listing_source`
- Ad group type: `SHOPPING_PRODUCT_ADS = 4` (nie 8!)

## Ważne

- **NIGDY nie usuwaj istniejących elementów** — wstrzymaj (PAUSED) zamiast usuwać
- **Zawsze dry-run** — pokaż co zostanie stworzone PRZED wykonaniem
- **Etykieta BDOS:DD.MM** — dodaj do każdej stworzonej/zmodyfikowanej kampanii
