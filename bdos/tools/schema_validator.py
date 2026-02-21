"""Waliduje SCHEMA z query_engine.py względem field_reference.json.

Sprawdza czy każde pole w SCHEMA istnieje w referencji pobranej z API.
Uruchamiany przez pytest (test_schema_validation.py).
"""

import json
from pathlib import Path

from bdos.engine.query_engine import SCHEMA

REFERENCE_PATH = Path(__file__).parent.parent / "data" / "field_reference.json"


def load_reference() -> dict:
    """Wczytuje referencję pól z JSON."""
    if not REFERENCE_PATH.exists():
        raise FileNotFoundError(
            f"Brak pliku {REFERENCE_PATH}. "
            "Uruchom: python -m bdos.tools.generate_field_reference"
        )
    with open(REFERENCE_PATH, encoding="utf-8") as f:
        return json.load(f)


def validate_schema() -> list[str]:
    """Sprawdza wszystkie pola w SCHEMA.

    Zwraca listę błędów. Pusta lista = wszystko OK.
    """
    reference = load_reference()

    # Zbuduj płaski set wszystkich znanych pól
    known_fields = set()
    for resource, fields in reference.items():
        if resource.startswith("_"):
            continue
        known_fields.update(fields.keys())

    errors = []

    # Encje pominięte przy walidacji (brak w GoogleAdsFieldService)
    skip_entities = {"change_history"}

    for entity_name, entity_def in SCHEMA.items():
        if entity_name in skip_entities:
            continue

        # Waliduj fields
        for alias, gaql_field in entity_def.get("fields", {}).items():
            if gaql_field not in known_fields:
                errors.append(
                    f"[{entity_name}] pole '{alias}' -> '{gaql_field}' "
                    f"nie istnieje w API"
                )

        # Waliduj metrics
        for alias, gaql_field in entity_def.get("metrics", {}).items():
            if gaql_field not in known_fields:
                errors.append(
                    f"[{entity_name}] metryka '{alias}' -> '{gaql_field}' "
                    f"nie istnieje w API"
                )

        # Waliduj segments
        for seg in entity_def.get("segments", []):
            seg_field = f"segments.{seg}"
            if seg_field not in known_fields:
                errors.append(
                    f"[{entity_name}] segment '{seg}' -> '{seg_field}' "
                    f"nie istnieje w API"
                )

    return errors


if __name__ == "__main__":
    errors = validate_schema()
    if errors:
        print(f"Znaleziono {len(errors)} bledow w SCHEMA:")
        for e in errors:
            print(f"  {e}")
    else:
        print("SCHEMA OK — wszystkie pola istnieja w API")
