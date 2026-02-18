# Wiedza ekspercka — Diagnostyka i analiza

## Zasady analizy kampanii

1. **ZAWSZE filtruj po `campaign.status = 'ENABLED'`** — wyłączone kampanie nie mają sensu
2. Alternatywnie: kampanie z kliknięciami w ostatnim czasie
3. `PRESENCE` = prawidłowe ustawienie geo dla biznesów lokalnych
4. `PRESENCE_OR_INTEREST` = złe dla lokalnych (wyświetla się ludziom szukającym O mieście, nie w nim)

## Gdzie szukać lokalizacji per typ kampanii

| Typ kampanii | Lokalizacje w | Zasób API |
|---|---|---|
| Search | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| Display | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| Video | campaign level | `campaign_criterion` type=LOCATION / PROXIMITY |
| PMax | campaign level | `campaign_criterion` type=LOCATION |
| **Demand Gen** | **ad group level** | **`ad_group_criterion` type=LOCATION** |

Demand Gen NIE trzyma lokalizacji w `campaign_criterion` — zawsze sprawdzaj `ad_group_criterion`.
Jeśli Demand Gen używa promienia (radius/proximity) — to jest na poziomie kampanii.

## Geo target constants

Aby zdekodować ID lokalizacji → nazwa, użyj `GeoTargetConstantService` lub sprawdź po nazwie kampanii.

## Enum: PositiveGeoTargetType

| Wartość | Nazwa | Znaczenie |
|---|---|---|
| 5 | PRESENCE_OR_INTEREST | Ludzie w lokalizacji LUB zainteresowani nią — **źle dla lokalnych** |
| 6 | SEARCH_INTEREST | Tylko ludzie szukający o lokalizacji — **najgorsze dla lokalnych** |
| 7 | PRESENCE | Tylko ludzie fizycznie w lokalizacji — **dobrze dla lokalnych** |

## Enum: NegativeGeoTargetType

| Wartość | Nazwa |
|---|---|
| 4 | PRESENCE_OR_INTEREST |
| 5 | PRESENCE |

## Enum: CriterionType (najczęstsze)

| Wartość | Typ |
|---|---|
| 2 | KEYWORD |
| 3 | LOCATION |
| 4 | PROXIMITY |
| 6 | GENDER |
| 10 | USER_INTEREST |
| 12 | INCOME_RANGE |
| 13 | PARENTAL_STATUS |
| 24 | CUSTOM_AUDIENCE |
| 34 | LOCATION_GROUP |
| 35 | AUDIENCE |

## Enum: BiddingStrategyType

| Wartość | Nazwa |
|---|---|
| 2 | ENHANCED_CPC |
| 3 | MANUAL_CPC |
| 4 | MANUAL_CPM |
| 6 | TARGET_CPA |
| 8 | TARGET_ROAS |
| 9 | MAXIMIZE_CLICKS |
| 10 | MAXIMIZE_CONVERSIONS |
| 11 | MAXIMIZE_CONVERSION_VALUE |
| 13 | MANUAL_CPV |
| 15 | TARGET_IMPRESSION_SHARE |

## Enum: AdvertisingChannelType

| Wartość | Typ |
|---|---|
| 2 | SEARCH |
| 3 | DISPLAY |
| 4 | SHOPPING |
| 6 | VIDEO |
| 10 | PERFORMANCE_MAX |
| 14 | DEMAND_GEN |

## Pola wymagające uwagi

- `campaign_criterion.type` w protobuf to `type_` (z podkreślnikiem) — Python rezerwuje `type`
- Gdy filtrujesz po polu w WHERE, musi być też w SELECT
- Protobuf `use_proto_plus=False`: pola enum zwracają int, trzeba mapować ręcznie w ENUM_MAPS (client.py)

## Obszary do uzupełnienia

- **CPA / ROAS / CTR** — progi referencyjne per branża i typ kampanii
- **Lost Impression Share** — diagnostyka budżetowa i rankingowa (search_lost_is_budget, search_lost_is_rank)
- **Quality Score** — analiza komponentów (expected_ctr, ad_relevance, landing_page_experience)
- **Search Partners** — kiedy warto wyłączyć, jak mierzyć wpływ
- **Search terms waste** — automatyczna identyfikacja marnowanych fraz, progi kosztu bez konwersji
- **Priorytetyzacja** — jak ważyć problemy (high/medium/low) na podstawie wpływu finansowego
- **Tracking** — weryfikacja poprawności śledzenia konwersji, rozbieżności GA4 vs Google Ads
