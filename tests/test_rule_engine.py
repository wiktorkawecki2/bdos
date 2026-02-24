"""Testy rule_engine — parsowanie warunków, ewaluacja reguł."""

import pytest
from unittest.mock import MagicMock, patch

from bdos.core.formatter import Finding
from bdos.engine.rule_engine import RuleEngine


@pytest.fixture
def rule_engine():
    engine = MagicMock()
    return RuleEngine(engine=engine)


class TestConditionParsing:
    """Testy parsowania warunków."""

    def test_simple_gt(self, rule_engine):
        assert rule_engine._check_condition("cpa > 150", {"cpa": 200}) is True
        assert rule_engine._check_condition("cpa > 150", {"cpa": 100}) is False

    def test_simple_lt(self, rule_engine):
        assert rule_engine._check_condition("ctr < 2", {"ctr": 1.5}) is True
        assert rule_engine._check_condition("ctr < 2", {"ctr": 3.0}) is False

    def test_eq(self, rule_engine):
        assert rule_engine._check_condition("conversions = 0", {"conversions": 0}) is True
        assert rule_engine._check_condition("conversions = 0", {"conversions": 5}) is False

    def test_and(self, rule_engine):
        row = {"cost": 200, "conversions": 0}
        assert rule_engine._check_condition("cost > 100 AND conversions = 0", row) is True

        row2 = {"cost": 200, "conversions": 5}
        assert rule_engine._check_condition("cost > 100 AND conversions = 0", row2) is False

    def test_string_eq(self, rule_engine):
        assert rule_engine._check_condition("type = 'display'", {"type": "display"}) is True
        assert rule_engine._check_condition("type = 'display'", {"type": "search"}) is False

    def test_expression_multiply(self, rule_engine):
        row = {"cost": 40, "budget": 100}
        assert rule_engine._check_condition("cost < budget * 0.5", row) is True

        row2 = {"cost": 80, "budget": 100}
        assert rule_engine._check_condition("cost < budget * 0.5", row2) is False

    def test_missing_field(self, rule_engine):
        assert rule_engine._check_condition("cpa > 150", {"cost": 100}) is False

    def test_ge_le(self, rule_engine):
        assert rule_engine._check_condition("cost >= 100", {"cost": 100}) is True
        assert rule_engine._check_condition("cost <= 100", {"cost": 100}) is True
        assert rule_engine._check_condition("cost >= 100", {"cost": 99}) is False

    def test_negative_number(self, rule_engine):
        """Warunki z ujemnymi liczbami (np. cost_change_pct < -50)."""
        assert rule_engine._check_condition("cost_change_pct < -50", {"cost_change_pct": -70}) is True
        assert rule_engine._check_condition("cost_change_pct < -50", {"cost_change_pct": -30}) is False
        assert rule_engine._check_condition("cost_change_pct > -20", {"cost_change_pct": -10}) is True

    def test_or_condition(self, rule_engine):
        row = {"cost": 200, "ctr": 0.5}
        assert rule_engine._check_condition("cost > 100 OR ctr < 1", row) is True
        row2 = {"cost": 50, "ctr": 2.0}
        assert rule_engine._check_condition("cost > 100 OR ctr < 1", row2) is False


class TestRuleEvaluation:
    """Testy ewaluacji reguł na danych."""

    def test_evaluate_rule_finds_matches(self, rule_engine, sample_account, sample_campaigns):
        rule = sample_account.rules[0]  # CPA > 150
        findings = rule_engine._evaluate_rule(rule, sample_campaigns)

        # Generic PL (CPA 420) i Test Campaign (CPA 1725) powinny matchować
        assert len(findings) >= 2
        assert all(f.severity == "high" for f in findings)
        names = [f.entity_name for f in findings]
        assert "Generic PL" in names
        assert "Test Campaign" in names

    def test_evaluate_rule_budget_constraint(self, rule_engine, sample_account, sample_campaigns):
        rule = sample_account.rules[2]  # search_lost_is_budget > 15
        findings = rule_engine._evaluate_rule(rule, sample_campaigns)

        # Brand PL ma 34%
        assert len(findings) >= 1
        names = [f.entity_name for f in findings]
        assert "Brand PL" in names

    def test_evaluate_rule_search_terms(self, rule_engine, sample_account, sample_search_terms):
        rule = sample_account.rules[1]  # cost > 80 AND conversions = 0
        findings = rule_engine._evaluate_rule(rule, sample_search_terms)

        # "darmowe oprogramowanie" (456), "jak zrobić..." (189), "torrent" (123)
        assert len(findings) == 3
        terms = [f.entity_name for f in findings]
        assert "darmowe oprogramowanie" in terms

    def test_message_formatting(self, rule_engine, sample_account, sample_campaigns):
        rule = sample_account.rules[0]
        findings = rule_engine._evaluate_rule(rule, sample_campaigns)

        # Sprawdź czy message ma wypełnione placeholdery
        for f in findings:
            assert "{" not in f.message  # żadnych niewypełnionych placeholderów
            assert "PLN" in f.message or "CPA" in f.message


class TestDiagnosticRun:
    """Test pełnego uruchomienia diagnostyki (z mockowanym engine)."""

    def test_run_groups_by_entity(self, sample_account, sample_campaigns, sample_search_terms):
        engine = MagicMock()

        def mock_execute(entity, **kwargs):
            result = MagicMock()
            if entity == "campaigns":
                result.data = sample_campaigns
            elif entity == "search_terms":
                result.data = sample_search_terms
            else:
                result.data = []
            return result

        engine.execute = mock_execute
        rule_engine = RuleEngine(engine=engine)

        report = rule_engine.run(sample_account, days=14)

        # Powinno być: 2+ z campaigns (CPA) + 1+ z campaigns (budget) + 3 z search_terms
        assert len(report.findings) >= 5
        assert report.account_name == "Test Account"

        # Sprawdź sortowanie: high przed medium
        severities = [f.severity for f in report.findings]
        high_idx = [i for i, s in enumerate(severities) if s == "high"]
        medium_idx = [i for i, s in enumerate(severities) if s == "medium"]
        if high_idx and medium_idx:
            assert max(high_idx) < min(medium_idx)

    def test_run_continues_on_query_error(self, sample_account, sample_campaigns):
        """Gdy execute rzuci wyjątek dla jednej encji, reszta się wykonuje."""
        engine = MagicMock()

        def mock_execute(entity, **kwargs):
            if entity == "search_terms":
                raise RuntimeError("API timeout")
            result = MagicMock()
            result.data = sample_campaigns
            return result

        engine.execute = mock_execute
        rule_engine = RuleEngine(engine=engine)

        report = rule_engine.run(sample_account, days=14)

        # search_terms failuje, ale campaigns się wykonują — mamy findings
        assert len(report.findings) > 0
        assert report.queries_executed == 1  # tylko campaigns

    def test_run_logs_warning_on_query_error(self, sample_account, caplog):
        """Błąd execute logowany jako WARNING."""
        engine = MagicMock()
        engine.execute.side_effect = RuntimeError("Connection refused")
        rule_engine = RuleEngine(engine=engine)

        import logging
        with caplog.at_level(logging.WARNING, logger="bdos.engine.rule_engine"):
            report = rule_engine.run(sample_account, days=14)

        assert report.queries_executed == 0
        assert any("Query failed" in r.message for r in caplog.records)
        assert any("Connection refused" in r.message for r in caplog.records)
