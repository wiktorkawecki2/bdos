"""Testy registry — ładowanie kont z YAML."""

import pytest


def test_load_account(registry_with_account):
    acc = registry_with_account.get("test")
    assert acc.name == "Test Account"
    assert acc.id == "9999999999"
    assert acc.currency == "PLN"


def test_account_rules(registry_with_account):
    acc = registry_with_account.get("test")
    assert len(acc.rules) == 3
    assert acc.rules[0].name == "CPA za wysokie"
    assert acc.rules[0].severity == "high"


def test_aliases(registry_with_account):
    assert "test" in registry_with_account.aliases()


def test_all(registry_with_account):
    accs = registry_with_account.all()
    assert len(accs) == 1
    assert accs[0].alias == "test"


def test_missing_account(registry_with_account):
    with pytest.raises(KeyError):
        registry_with_account.get("nonexistent")


def test_save_account(tmp_dir):
    from bdos.core.registry import Registry
    reg = Registry(bdos_dir=tmp_dir)
    reg.save_account("nowy", {
        "name": "Nowe Konto",
        "id": "1111111111",
        "currency": "EUR",
        "rules": [],
    })
    acc = reg.get("nowy")
    assert acc.name == "Nowe Konto"
    assert acc.currency == "EUR"
