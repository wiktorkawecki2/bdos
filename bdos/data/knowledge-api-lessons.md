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
