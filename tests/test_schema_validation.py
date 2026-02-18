"""Test walidacji SCHEMA względem referencji pól Google Ads API.

Jeśli test failuje — pole w SCHEMA nie istnieje w API.
Uruchom: python -m gads.tools.generate_field_reference żeby odświeżyć referencję.
"""

import pytest
from pathlib import Path

from gads.tools.schema_validator import validate_schema, REFERENCE_PATH


@pytest.fixture(autouse=True)
def skip_if_no_reference():
    """Pomiń test jeśli referencja nie została wygenerowana."""
    if not REFERENCE_PATH.exists():
        pytest.skip("Brak field_reference.json — uruchom generate_field_reference")


def test_schema_fields_exist_in_api():
    """Każde pole w SCHEMA musi istnieć w referencji z GoogleAdsFieldService."""
    errors = validate_schema()
    if errors:
        msg = f"SCHEMA zawiera {len(errors)} nieistniejacych pol:\n"
        msg += "\n".join(f"  {e}" for e in errors)
        pytest.fail(msg)
