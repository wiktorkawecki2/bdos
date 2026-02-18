"""Fixtures do testów — mockowane dane, store w pamięci."""

import json
import tempfile
from pathlib import Path

import pytest
import yaml

from gads.core.store import Store
from gads.core.registry import Registry, Account


@pytest.fixture
def tmp_dir(tmp_path):
    """Tymczasowy katalog ~/.gads/."""
    return tmp_path


@pytest.fixture
def store(tmp_dir):
    """Store z SQLite w pamięci."""
    return Store(db_path=tmp_dir / "store.db")


@pytest.fixture
def sample_account():
    """Przykładowe konto z regułami."""
    return Account(
        alias="test",
        name="Test Account",
        id="9999999999",
        currency="PLN",
        rules=[
            {"name": "CPA za wysokie", "entity": "campaigns",
             "condition": "cpa > 150", "severity": "high",
             "message": "Kampania {name} — CPA {cpa} PLN"},
            {"name": "Marnowanie na frazy", "entity": "search_terms",
             "condition": "cost > 80 AND conversions = 0", "severity": "high",
             "message": "Fraza '{term}' — {cost} PLN, 0 konwersji"},
            {"name": "Ograniczenie budżetowe", "entity": "campaigns",
             "condition": "search_lost_is_budget > 15", "severity": "medium",
             "message": "Kampania {name} traci {search_lost_is_budget}% IS"},
        ],
    )


@pytest.fixture
def sample_campaigns():
    """Mockowane dane kampanii (po konwersji z micros)."""
    return [
        {"name": "Brand PL", "status": "enabled", "type": "search",
         "budget": 150.0, "impressions": 12450, "clicks": 890,
         "cost": 4523.0, "conversions": 67.0, "conv_value": 28450.0,
         "cpa": 67.51, "roas": 6.29, "ctr": 7.15,
         "search_lost_is_budget": 34.0, "search_lost_is_rank": 5.0},
        {"name": "Generic PL", "status": "enabled", "type": "search",
         "budget": 250.0, "impressions": 34200, "clicks": 1230,
         "cost": 18900.0, "conversions": 45.0, "conv_value": 15670.0,
         "cpa": 420.0, "roas": 0.83, "ctr": 3.60,
         "search_lost_is_budget": 8.0, "search_lost_is_rank": 50.0},
        {"name": "Shopping PL", "status": "enabled", "type": "shopping",
         "budget": 300.0, "impressions": 89000, "clicks": 3400,
         "cost": 12300.0, "conversions": 98.0, "conv_value": 45200.0,
         "cpa": 125.51, "roas": 3.67, "ctr": 3.82,
         "search_lost_is_budget": 12.0, "search_lost_is_rank": 33.0},
        {"name": "Test Campaign", "status": "enabled", "type": "search",
         "budget": 50.0, "impressions": 2100, "clicks": 89,
         "cost": 3450.0, "conversions": 2.0, "conv_value": 340.0,
         "cpa": 1725.0, "roas": 0.10, "ctr": 4.24,
         "search_lost_is_budget": 2.0, "search_lost_is_rank": 20.0},
    ]


@pytest.fixture
def sample_search_terms():
    """Mockowane dane fraz."""
    return [
        {"term": "oprogramowanie do faktur", "campaign": "Generic PL",
         "adgroup": "Oprogramowanie", "cost": 234.0, "conversions": 3.0},
        {"term": "darmowe oprogramowanie", "campaign": "Generic PL",
         "adgroup": "Oprogramowanie", "cost": 456.0, "conversions": 0.0},
        {"term": "jak zrobić fakturę samemu", "campaign": "Generic PL",
         "adgroup": "Faktury", "cost": 189.0, "conversions": 0.0},
        {"term": "najlepszy program do faktur", "campaign": "Generic PL",
         "adgroup": "Oprogramowanie", "cost": 320.0, "conversions": 5.0},
        {"term": "program do faktur torrent", "campaign": "Generic PL",
         "adgroup": "Oprogramowanie", "cost": 123.0, "conversions": 0.0},
    ]


@pytest.fixture
def registry_with_account(tmp_dir, sample_account):
    """Registry z jednym kontem."""
    accounts_dir = tmp_dir / "accounts"
    accounts_dir.mkdir()

    data = {
        "name": sample_account.name,
        "id": sample_account.id,
        "currency": sample_account.currency,
        "rules": [r.model_dump() for r in sample_account.rules],
    }
    with open(accounts_dir / "test.yaml", "w") as f:
        yaml.dump(data, f)

    return Registry(gads_dir=tmp_dir)
