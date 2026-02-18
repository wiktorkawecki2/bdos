"""Testy query_engine — budowanie GAQL, mapowanie pól, parsowanie SELECT."""

import pytest
from unittest.mock import MagicMock

from gads.core.client import AdsClient
from gads.engine.query_engine import QueryEngine, SCHEMA, SCHEMA_API_VERSION


@pytest.fixture
def engine():
    """Engine z mockowanym klientem."""
    client = MagicMock()
    client.account = MagicMock()
    client.account.id = "9999999999"
    return QueryEngine(client=client, store=None)


def test_build_basic(engine):
    gaql = engine.build("campaigns", days=30)
    assert "FROM campaign" in gaql
    assert "campaign.name" in gaql
    assert "LAST_30_DAYS" in gaql


def test_build_with_metrics(engine):
    gaql = engine.build("campaigns", metrics=["cost", "conversions", "cpa"], days=7)
    assert "metrics.cost_micros" in gaql
    assert "metrics.conversions" in gaql
    assert "metrics.cost_per_conversion" in gaql
    assert "LAST_7_DAYS" in gaql


def test_build_with_filters(engine):
    gaql = engine.build("campaigns", filters=["cost > 100"], days=30)
    # cost > 100 powinno być przetłumaczone na micros
    assert "100000000" in gaql


def test_build_with_sort(engine):
    gaql = engine.build("campaigns", sort="cost_desc", days=30)
    assert "ORDER BY metrics.cost_micros DESC" in gaql


def test_build_with_limit(engine):
    gaql = engine.build("campaigns", limit=50, days=30)
    assert "LIMIT 50" in gaql


def test_build_with_segment(engine):
    gaql = engine.build("campaigns", segment_by="date", days=30)
    assert "segments.date" in gaql


def test_build_search_terms(engine):
    gaql = engine.build("search_terms", days=30)
    assert "FROM search_term_view" in gaql
    assert "search_term_view.search_term" in gaql


def test_build_keywords(engine):
    gaql = engine.build("keywords", days=14)
    assert "FROM keyword_view" in gaql
    assert "ad_group_criterion.keyword.text" in gaql
    assert "LAST_14_DAYS" in gaql


def test_build_custom_dates(engine):
    gaql = engine.build("campaigns", date_from="2025-01-01", date_to="2025-01-31")
    assert '"2025-01-01"' in gaql
    assert '"2025-01-31"' in gaql


def test_build_unknown_entity(engine):
    with pytest.raises(ValueError, match="Nieznana encja"):
        engine.build("nonexistent")


def test_schema_has_required_entities():
    assert "campaigns" in SCHEMA
    assert "keywords" in SCHEMA
    assert "search_terms" in SCHEMA
    assert "ads" in SCHEMA
    assert "adgroups" in SCHEMA


def test_derived_metrics(engine):
    data = [
        {"cost": 100, "conversions": 10, "conv_value": 500},
        {"cost": 200, "conversions": 0, "conv_value": 0},
    ]
    result = engine._add_derived(data)
    assert result[0]["cpa"] == 10.0
    assert result[0]["roas"] == 5.0
    assert "cpa" not in result[1]  # 0 konwersji = brak CPA


def test_sort_space_format(engine):
    """Sort ze spacją: 'cost desc' powinien działać jak 'cost_desc'."""
    gaql = engine.build("campaigns", sort="cost desc", days=30)
    assert "ORDER BY metrics.cost_micros DESC" in gaql


def test_sort_space_asc(engine):
    gaql = engine.build("campaigns", sort="impressions asc", days=30)
    assert "ORDER BY metrics.impressions ASC" in gaql


def test_build_field_map(engine):
    """_build_field_map zwraca poprawne mapowanie gaql → alias."""
    field_map = engine._build_field_map("search_terms")
    assert field_map["search_term_view.search_term"] == "term"
    assert field_map["campaign.name"] == "campaign"
    assert field_map["ad_group.name"] == "adgroup"
    assert field_map["metrics.cost_micros"] == "cost"
    assert field_map["metrics.conversions"] == "conversions"


def test_build_field_map_campaigns(engine):
    field_map = engine._build_field_map("campaigns")
    assert field_map["campaign.name"] == "name"
    assert field_map["campaign_budget.amount_micros"] == "budget"
    assert field_map["metrics.cost_micros"] == "cost"
    assert field_map["metrics.search_budget_lost_impression_share"] == "search_lost_is_budget"


def test_build_field_map_keywords(engine):
    field_map = engine._build_field_map("keywords")
    assert field_map["ad_group_criterion.keyword.text"] == "keyword"
    assert field_map["ad_group_criterion.quality_info.quality_score"] == "quality_score"
    assert field_map["ad_group.name"] == "adgroup"


def test_schema_api_version():
    """SCHEMA_API_VERSION jest ustawiona."""
    assert SCHEMA_API_VERSION == "v23"


class TestParseSelectFields:
    """Testy parsowania SELECT z GAQL (client._parse_select_fields)."""

    @pytest.fixture
    def client(self):
        """Mockowany AdsClient do testowania _parse_select_fields."""
        c = MagicMock(spec=AdsClient)
        c._parse_select_fields = AdsClient._parse_select_fields.__get__(c)
        return c

    def test_multiline_gaql(self, client):
        gaql = """SELECT
  campaign.name,
  metrics.cost_micros,
  metrics.impressions
FROM campaign
WHERE segments.date DURING LAST_30_DAYS"""
        fields = client._parse_select_fields(gaql)
        assert fields == ["campaign.name", "metrics.cost_micros", "metrics.impressions"]

    def test_single_line_gaql(self, client):
        gaql = "SELECT campaign.name, metrics.clicks FROM campaign"
        fields = client._parse_select_fields(gaql)
        assert fields == ["campaign.name", "metrics.clicks"]

    def test_search_terms_gaql(self, client):
        gaql = """SELECT
  search_term_view.search_term,
  campaign.name,
  ad_group.name,
  metrics.cost_micros,
  metrics.conversions
FROM search_term_view
WHERE segments.date DURING LAST_30_DAYS"""
        fields = client._parse_select_fields(gaql)
        assert "search_term_view.search_term" in fields
        assert "metrics.cost_micros" in fields
        assert len(fields) == 5

    def test_empty_gaql(self, client):
        assert client._parse_select_fields("") == []
        assert client._parse_select_fields("garbage") == []

    def test_with_segments(self, client):
        gaql = """SELECT
  campaign.name,
  metrics.cost_micros,
  segments.date
FROM campaign
WHERE segments.date DURING LAST_7_DAYS"""
        fields = client._parse_select_fields(gaql)
        assert "segments.date" in fields
        assert len(fields) == 3
