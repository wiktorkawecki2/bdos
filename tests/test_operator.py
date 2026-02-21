"""Testy operator — safety, dry-run."""

import pytest
from unittest.mock import MagicMock

from bdos.core.registry import Account, SafetyLimits
from bdos.engine.operator import Operator


@pytest.fixture
def operator(store, sample_account):
    client = MagicMock()
    client.account = sample_account
    engine = MagicMock()

    # Mock _find_campaign
    engine.execute.return_value = MagicMock(data=[
        {"name": "Brand PL", "budget": 150.0, "cost": 100},
        {"name": "Generic PL", "budget": 250.0, "cost": 200},
    ])

    op = Operator(client=client, engine=engine, store=store)
    return op


def test_budget_dry_run(operator):
    result = operator.set_budget("Brand PL", 200.0, confirm=False)
    assert result.executed is False
    assert "150" in result.preview
    assert "200" in result.preview


def test_budget_confirm(operator):
    result = operator.set_budget("Brand PL", 200.0, confirm=True)
    assert result.executed is True
    assert result.operation_id is not None


def test_budget_campaign_not_found(operator):
    result = operator.set_budget("Nonexistent", 200.0)
    assert result.error is not None
    assert "Nie znaleziono" in result.error


def test_budget_exceeds_safety_limit(operator):
    # Max 50% change, 150 → 300 = 100% change
    result = operator.set_budget("Brand PL", 300.0, confirm=True)
    assert result.error is not None
    assert "przekracza limit" in result.error


def test_budget_blocked_campaign(operator, sample_account):
    sample_account.safety.blocked_campaigns = ["Brand PL"]
    operator.account = sample_account
    result = operator.set_budget("Brand PL", 200.0, confirm=True)
    assert result.error is not None
    assert "zablokowana" in result.error


def test_pause_dry_run(operator):
    result = operator.pause("campaign", "Test Campaign", confirm=False)
    assert result.executed is False
    assert "Pauza" in result.preview


def test_pause_confirm(operator):
    result = operator.pause("campaign", "Test Campaign", confirm=True)
    assert result.executed is True


def test_add_negatives_dry_run(operator):
    result = operator.add_negatives(["darmowe", "torrent"], "account", confirm=False)
    assert result.executed is False
    assert "darmowe" in result.preview
    assert "torrent" in result.preview


def test_add_negatives_confirm(operator):
    result = operator.add_negatives(["darmowe"], "account", confirm=True)
    assert result.executed is True
    assert result.after["negatives_added"] == ["darmowe"]
