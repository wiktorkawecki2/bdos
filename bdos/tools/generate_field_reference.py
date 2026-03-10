"""Generuje referencję pól Google Ads API z GoogleAdsFieldService.

Odpytuje API i zapisuje JSON z listą pól per resource.
Uruchom po zmianie wersji API:

    python -m bdos.tools.generate_field_reference

Wymaga credentials w ~/.bdos/credentials.yaml.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from bdos.core.registry import Registry
from bdos.engine.query_engine import SCHEMA_API_VERSION


# Resources używane w SCHEMA — odpytujemy pola dla każdego
RESOURCES = [
    "campaign",
    "campaign_budget",
    "ad_group",
    "ad_group_ad",
    "ad_group_criterion",
    "keyword_view",
    "search_term_view",
    "geographic_view",
    "user_location_view",
    "campaign_criterion",
    "campaign_search_term_view",
    "asset",
    "asset_group",
    "asset_group_asset",
    "metrics",
    "segments",
]


def generate():
    reg = Registry()
    creds = reg.credentials
    accounts = reg.all()
    if not accounts:
        print("Brak kont w ~/.bdos/accounts.yaml")
        sys.exit(1)

    # Użyj pierwszego konta
    account = accounts[0]
    from bdos.core.client import AdsClient
    client = AdsClient(account=account, credentials=creds)

    service = client._client.get_service("GoogleAdsFieldService")

    reference = {}

    for resource in RESOURCES:
        print(f"  Pobieram pola: {resource}...")
        query = f"SELECT name, category, data_type, selectable, filterable, sortable, selectable_with WHERE name LIKE '{resource}.%'"
        try:
            response = service.search_google_ads_fields(query=query)
            fields = {}
            for field in response:
                fields[field.name] = {
                    "category": _category_name(field.category),
                    "data_type": _data_type_name(field.data_type),
                    "selectable": field.selectable,
                    "filterable": field.filterable,
                    "sortable": field.sortable,
                    "selectable_with": list(field.selectable_with),
                }
            reference[resource] = fields
            print(f"    -> {len(fields)} pól")
        except Exception as e:
            print(f"    BLAD: {e}")

    # Dodaj metadane
    output = {
        "_meta": {
            "api_version": SCHEMA_API_VERSION,
            "generated": datetime.now().isoformat(),
            "total_fields": sum(len(v) for v in reference.values()),
            "resources": len(reference),
        },
        **reference,
    }

    # Zapisz
    output_path = Path(__file__).parent.parent / "data" / "field_reference.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\nZapisano: {output_path}")
    print(f"API: {SCHEMA_API_VERSION}")
    print(f"Razem: {output['_meta']['total_fields']} pól z {output['_meta']['resources']} resources")


def _category_name(val) -> str:
    mapping = {0: "unspecified", 2: "resource", 3: "attribute", 5: "segment", 6: "metric"}
    return mapping.get(val, str(val))


def _data_type_name(val) -> str:
    mapping = {
        0: "unspecified", 1: "boolean", 2: "date", 3: "double", 4: "enum",
        5: "float", 6: "int32", 7: "int64", 8: "message", 9: "resource_name",
        10: "string", 11: "uint64",
    }
    return mapping.get(val, str(val))


if __name__ == "__main__":
    generate()
