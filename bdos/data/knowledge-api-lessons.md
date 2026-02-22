# Lekcje z błędów API

## Listing Group Filters — NIE kasuj drzewa, rozwijaj

**Błąd**: Usunięcie całego drzewa listing group filters i stworzenie nowego od zera.

**Przyczyna**: Kampania PMax miała drzewo po `custom_label_0`, a skrypt skasował je i stworzył płaskie drzewo po `product_item_id`. Kampania zaczęła celować we wszystkie produkty zamiast tylko w przemysłowe.

**Rozwiązanie**:
1. ZAWSZE sprawdź wymiar drzewa (custom_label_0, brand, category) PRZED modyfikacją
2. Rozwiń odpowiedni node (zmień UNIT_INCLUDED → SUBDIVISION + dzieci) zamiast kasować całe drzewo
3. Sprawdź `case_value.product_custom_attribute`, `product_type`, `product_brand`, `product_category` — nie tylko `product_item_id`

## ProductCustomAttribute.index — to ENUM, nie int

**Błąd**: `ProductCustomAttribute(index=0)` — custom_label_0 nie działał.

**Przyczyna**: `index=0` to enum `UNSPECIFIED`, nie custom_label_0. Protobuf enumy Google Ads zaczynają wartości od 2.

**Rozwiązanie**: Enum `ListingGroupFilterCustomAttributeIndex`:
- 0 = UNSPECIFIED
- 1 = UNKNOWN
- **2 = INDEX0** (custom_label_0)
- 3 = INDEX1 (custom_label_1)
- 4 = INDEX2
- 5 = INDEX3
- 6 = INDEX4

## SUBDIVISION_MUST_HAVE_EVERYTHING_ELSE_CHILD

**Błąd**: API odrzuciło operację mutate z listing group filters.

**Przyczyna**: Każdy node typu SUBDIVISION musi mieć dziecko "everything else" (catch-all) — ten sam wymiar ale bez wartości.

**Rozwiązanie**: Zawsze dodawaj catch-all. Przykłady:
- `ProductItemId()` bez value
- `ProductCustomAttribute(index=2)` bez value
- `ProductBrand()` bez value

## listing_source = 2 (SHOPPING)

**Błąd**: listing_source=0 przy tworzeniu listing group filters.

**Przyczyna**: Istniejące filtry mogą mieć listing_source=0 (UNSPECIFIED), ale przy tworzeniu nowych trzeba jawnie ustawić 2 (SHOPPING).

**Rozwiązanie**: Zawsze `listing_source = 2` przy create.

## Standard Shopping vs PMax — INNE enumy product partitions

**Błąd**: Użycie `type_=3` (UNIT_BIDDABLE) i `type_=4` (UNIT_EXCLUDED) przy tworzeniu product partitions w kampanii Standard Shopping.

**Przyczyna**: PMax `asset_group_listing_group_filter` i Standard Shopping `ad_group_criterion.listing_group` mają RÓŻNE enumy:

| | PMax (AssetGroupListingGroupFilter) | Standard Shopping (ListingGroup) |
|---|---|---|
| Subdivision | type_=2 (SUBDIVISION) | type_=2 (SUBDIVISION) |
| Included | type_=3 (UNIT_INCLUDED) | type_=3 (UNIT) |
| Excluded | type_=4 (UNIT_EXCLUDED) | type_=3 (UNIT) + `negative=True` |
| "Everything else" | case_value bez value + UNIT_EXCLUDED | case_value bez value + `negative=True` |

**Rozwiązanie**:
- Standard Shopping: UNIT (type_=3) dla wszystkiego. Wykluczenie = `criterion.negative = True`
- PMax: UNIT_INCLUDED (3) vs UNIT_EXCLUDED (4). Wykluczenie = osobny typ
- Standard Shopping NIE MA `listing_source` — to pole jest tylko w PMax
- Ad group type: `SHOPPING_PRODUCT_ADS = 4` (NIE 8!)
