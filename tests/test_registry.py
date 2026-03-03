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


def test_fuzzy_ambiguous_raises(tmp_dir):
    """Fuzzy match na 'brand' z kontami brand-pl i brand-de → KeyError."""
    import yaml
    from bdos.core.registry import Registry
    data = {
        "brand-pl": {"name": "Brand PL", "id": "1111111111", "currency": "PLN", "rules": []},
        "brand-de": {"name": "Brand DE", "id": "2222222222", "currency": "EUR", "rules": []},
    }
    with open(tmp_dir / "accounts.yaml", "w") as f:
        yaml.dump(data, f)
    reg = Registry(bdos_dir=tmp_dir)
    with pytest.raises(KeyError, match="pasuje do 2 kont"):
        reg.get("brand")


def test_fuzzy_unique_match(tmp_dir):
    """Fuzzy match z jednym pasującym kontem → zwraca je."""
    import yaml
    from bdos.core.registry import Registry
    data = {
        "brand-pl": {"name": "Brand PL", "id": "1111111111", "currency": "PLN", "rules": []},
        "shopping-de": {"name": "Shopping DE", "id": "2222222222", "currency": "EUR", "rules": []},
    }
    with open(tmp_dir / "accounts.yaml", "w") as f:
        yaml.dump(data, f)
    reg = Registry(bdos_dir=tmp_dir)
    acc = reg.get("brand")
    assert acc.alias == "brand-pl"


def test_fuzzy_separator_swap(tmp_dir):
    """Zamiana separatora . ↔ - działa."""
    import yaml
    from bdos.core.registry import Registry
    data = {
        "brand.pl": {"name": "Brand PL", "id": "1111111111", "currency": "PLN", "rules": []},
    }
    with open(tmp_dir / "accounts.yaml", "w") as f:
        yaml.dump(data, f)
    reg = Registry(bdos_dir=tmp_dir)
    acc = reg.get("brand-pl")
    assert acc.alias == "brand.pl"
