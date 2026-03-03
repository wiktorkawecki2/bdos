"""Testy query_engine — budowanie GAQL, mapowanie pól, parsowanie SELECT."""

import pytest
from unittest.mock import MagicMock

from bdos.core.client import AdsClient
from bdos.engine.query_engine import QueryEngine, SCHEMA, SCHEMA_API_VERSION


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


def test_build_default_metrics_include_all(engine):
    """Domyślne metryki = WSZYSTKIE ze SCHEMA, nie tylko 5 podstawowych."""
    gaql = engine.build("campaigns", days=30)
    assert "metrics.cost_micros" in gaql
    assert "metrics.clicks" in gaql
    assert "metrics.impressions" in gaql
    assert "metrics.search_impression_share" in gaql
    assert "metrics.search_budget_lost_impression_share" in gaql
    assert "metrics.search_rank_lost_impression_share" in gaql
    assert "metrics.ctr" in gaql
    assert "metrics.average_cpc" in gaql


def test_build_with_metrics(engine):
    gaql = engine.build("campaigns", metrics=["cost", "conversions"], days=7)
    assert "metrics.cost_micros" in gaql
    assert "metrics.conversions_by_conversion_date" in gaql
    assert "segments.date" in gaql  # auto-dodane dla _by_conversion_date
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
    assert "geo_performance" in SCHEMA
    assert "user_locations" in SCHEMA
    assert "location_targeting" in SCHEMA
    assert "proximity" in SCHEMA
    assert "geo_settings" in SCHEMA
    assert "shopping_performance" in SCHEMA


def test_build_shopping_performance(engine):
    """shopping_performance — pola produktowe, _by_conversion_date, agregacja."""
    gaql = engine.build("shopping_performance", fields=["product_type_l1"], days=30)
    assert "FROM shopping_performance_view" in gaql
    assert "segments.product_type_l1" in gaql
    assert "metrics.conversions_by_conversion_date" in gaql
    assert "segments.date" in gaql  # auto-dodane dla _by_conversion_date


def test_build_shopping_performance_selected_fields(engine):
    """shopping_performance z wybranymi polami produktowymi."""
    gaql = engine.build(
        "shopping_performance",
        fields=["campaign", "product_brand", "product_item_id"],
        metrics=["cost", "conv_value"],
        days=7,
    )
    assert "campaign.name" in gaql
    assert "segments.product_brand" in gaql
    assert "segments.product_item_id" in gaql
    assert "metrics.cost_micros" in gaql
    assert "metrics.conversions_value_by_conversion_date" in gaql
    assert "LAST_7_DAYS" in gaql


def test_derived_metrics(engine):
    data = [
        {"cost": 100, "conversions": 10, "conv_value": 500, "clicks": 200},
        {"cost": 200, "conversions": 0, "conv_value": 0, "clicks": 50},
    ]
    result = engine._add_derived(data)
    assert result[0]["cpa"] == 10.0
    assert result[0]["roas"] == 500  # 500% (int, procentowy format)
    assert result[0]["cpc"] == 0.5
    assert result[0]["conv_rate"] == 5.0  # 10/200 * 100
    assert "cpa" not in result[1]  # 0 konwersji = brak CPA
    assert "conv_rate" not in result[1]  # 0 konwersji = brak Conv.Rate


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


def test_build_geo_performance(engine):
    """geo_performance — geographic_view z metrykami i date range."""
    gaql = engine.build("geo_performance", days=30)
    assert "FROM geographic_view" in gaql
    assert "geographic_view.country_criterion_id" in gaql
    assert "geographic_view.location_type" in gaql
    assert "campaign.advertising_channel_type" in gaql
    assert "LAST_30_DAYS" in gaql


def test_build_user_locations(engine):
    """user_locations — user_location_view z metrykami."""
    gaql = engine.build("user_locations", days=30)
    assert "FROM user_location_view" in gaql
    assert "user_location_view.country_criterion_id" in gaql
    assert "user_location_view.targeting_location" in gaql


def test_build_location_targeting_no_date(engine):
    """location_targeting — campaign_criterion bez date range, z base_filter."""
    gaql = engine.build("location_targeting")
    assert "FROM campaign_criterion" in gaql
    assert "campaign_criterion.type = 'LOCATION'" in gaql
    assert "campaign_criterion.location.geo_target_constant" in gaql
    # Nie powinno być date range
    assert "segments.date" not in gaql
    assert "LAST_30_DAYS" not in gaql


def test_build_proximity_no_date(engine):
    """proximity — campaign_criterion z base_filter PROXIMITY."""
    gaql = engine.build("proximity")
    assert "FROM campaign_criterion" in gaql
    assert "campaign_criterion.type = 'PROXIMITY'" in gaql
    assert "campaign_criterion.proximity.radius" in gaql
    assert "campaign_criterion.proximity.address.city_name" in gaql
    assert "segments.date" not in gaql


def test_build_geo_settings(engine):
    """geo_settings — campaign z geo_target_type_setting, bez date range."""
    gaql = engine.build("geo_settings")
    assert "FROM campaign" in gaql
    assert "campaign.geo_target_type_setting.positive_geo_target_type" in gaql
    assert "campaign.geo_target_type_setting.negative_geo_target_type" in gaql
    assert "segments.date" not in gaql


def test_filter_no_substring_replace(engine):
    """Filtr 'campaign_type = SEARCH' nie zamienia 'campaign' na 'campaign.name'."""
    gaql = engine.build("geo_performance", filters=["campaign_type = SEARCH"], days=30)
    assert "campaign.advertising_channel_type = 'SEARCH'" in gaql
    assert "campaign.name_type" not in gaql


def test_filter_word_boundary(engine):
    """Filtr 'cost > 100' nie zamienia 'cost' wewnątrz 'avg_cpc' itp."""
    gaql = engine.build("campaigns", filters=["cost > 100"], days=30)
    assert "100000000" in gaql
    assert "campaign.name" in gaql  # pole 'name' nie zmienione


def test_build_field_map_geo_performance(engine):
    """field_map dla geo_performance."""
    fm = engine._build_field_map("geo_performance")
    assert fm["geographic_view.country_criterion_id"] == "country_id"
    assert fm["geographic_view.location_type"] == "location_type"
    assert fm["campaign.name"] == "campaign"
    assert fm["metrics.cost_micros"] == "cost"


def test_build_field_map_proximity(engine):
    """field_map dla proximity."""
    fm = engine._build_field_map("proximity")
    assert fm["campaign_criterion.proximity.radius"] == "radius"
    assert fm["campaign_criterion.proximity.radius_units"] == "radius_units"
    assert fm["campaign_criterion.proximity.address.city_name"] == "city"


class TestAggregation:
    """Testy agregacji wierszy dziennych (_aggregate_daily_rows)."""

    @pytest.fixture
    def engine(self):
        client = MagicMock()
        client.account = MagicMock()
        client.account.id = "9999999999"
        return QueryEngine(client=client, store=None)

    def test_aggregate_sums_metrics(self, engine):
        """Metryki addytywne (cost, clicks, etc.) sumują się."""
        data = [
            {"name": "Camp A", "status": "enabled", "cost": 100, "clicks": 50,
             "impressions": 1000, "conversions": 2.0, "conv_value": 500.0,
             "date": "2026-01-01"},
            {"name": "Camp A", "status": "enabled", "cost": 150, "clicks": 70,
             "impressions": 1200, "conversions": 3.0, "conv_value": 800.0,
             "date": "2026-01-02"},
            {"name": "Camp B", "status": "enabled", "cost": 50, "clicks": 30,
             "impressions": 600, "conversions": 1.0, "conv_value": 200.0,
             "date": "2026-01-01"},
        ]
        result = engine._aggregate_daily_rows(data, "campaigns")
        assert len(result) == 2

        camp_a = next(r for r in result if r["name"] == "Camp A")
        assert camp_a["cost"] == 250
        assert camp_a["clicks"] == 120
        assert camp_a["impressions"] == 2200
        assert camp_a["conversions"] == 5.0
        assert camp_a["conv_value"] == 1300.0
        assert "date" not in camp_a

    def test_aggregate_recalculates_ctr(self, engine):
        """CTR jest przeliczany z sum (clicks/impressions)."""
        data = [
            {"name": "C", "status": "enabled", "cost": 100, "clicks": 10,
             "impressions": 1000, "conversions": 0, "conv_value": 0,
             "ctr": 1.0, "date": "2026-01-01"},
            {"name": "C", "status": "enabled", "cost": 100, "clicks": 30,
             "impressions": 1000, "conversions": 0, "conv_value": 0,
             "ctr": 3.0, "date": "2026-01-02"},
        ]
        result = engine._aggregate_daily_rows(data, "campaigns")
        assert len(result) == 1
        # CTR = 40/2000 * 100 = 2.0%
        assert result[0]["ctr"] == 2.0

    def test_aggregate_weighted_is(self, engine):
        """Search IS jest impression-weighted average."""
        data = [
            {"name": "C", "status": "enabled", "cost": 100, "clicks": 10,
             "impressions": 1000, "conversions": 0, "conv_value": 0,
             "search_impr_share": 0.8, "date": "2026-01-01"},
            {"name": "C", "status": "enabled", "cost": 100, "clicks": 10,
             "impressions": 3000, "conversions": 0, "conv_value": 0,
             "search_impr_share": 0.4, "date": "2026-01-02"},
        ]
        result = engine._aggregate_daily_rows(data, "campaigns")
        # Weighted: (0.8*1000 + 0.4*3000) / (1000+3000) = 2000/4000 = 0.5
        assert abs(result[0]["search_impr_share"] - 0.5) < 0.001

    def test_aggregate_empty_data(self, engine):
        assert engine._aggregate_daily_rows([], "campaigns") == []

    def test_aggregate_preserves_non_metric_fields(self, engine):
        """Stabilne pola (name, status) zachowane, niestabilne (bid_strategy, budget) brane z najnowszego dnia."""
        data = [
            {"name": "C", "status": "enabled", "bid_strategy": "maximize_conversion_value",
             "cost": 50, "clicks": 10, "impressions": 500,
             "conversions": 1, "conv_value": 100, "date": "2026-01-01"},
        ]
        result = engine._aggregate_daily_rows(data, "campaigns")
        assert result[0]["status"] == "enabled"
        # Niestabilne pola zachowane — brane z najnowszego dnia
        assert result[0]["bid_strategy"] == "maximize_conversion_value"

    def test_aggregate_unstable_fields_latest_day(self, engine):
        """Niestabilne pola (budget, bid_strategy, target_roas) brane z najnowszego dnia."""
        data = [
            {"name": "C", "status": "enabled", "bid_strategy": "maximize_clicks",
             "budget": 10.0, "target_roas": None,
             "cost": 50, "clicks": 10, "impressions": 500,
             "conversions": 1, "conv_value": 100, "date": "2026-01-01"},
            {"name": "C", "status": "enabled", "bid_strategy": "maximize_conversion_value",
             "budget": 20.0, "target_roas": 3.0,
             "cost": 80, "clicks": 15, "impressions": 700,
             "conversions": 2, "conv_value": 300, "date": "2026-01-15"},
            {"name": "C", "status": "enabled", "bid_strategy": "maximize_conversion_value",
             "budget": 30.0, "target_roas": 5.0,
             "cost": 90, "clicks": 20, "impressions": 800,
             "conversions": 3, "conv_value": 500, "date": "2026-01-30"},
        ]
        result = engine._aggregate_daily_rows(data, "campaigns")
        assert len(result) == 1
        r = result[0]
        # Metryki zsumowane
        assert r["cost"] == 220
        assert r["clicks"] == 45
        # Niestabilne pola z najnowszego dnia (2026-01-30)
        assert r["bid_strategy"] == "maximize_conversion_value"
        assert r["budget"] == 30.0
        assert r["target_roas"] == 5.0

    def test_parse_sort_params(self):
        """_parse_sort_params parsuje 'cost desc' poprawnie."""
        assert QueryEngine._parse_sort_params("cost desc") == ("cost", "DESC")
        assert QueryEngine._parse_sort_params("clicks asc") == ("clicks", "ASC")
        assert QueryEngine._parse_sort_params("cost_desc") == ("cost", "DESC")
        assert QueryEngine._parse_sort_params("cost") == ("cost", "DESC")

    def test_post_aggregate_sort_limit(self, engine):
        data = [
            {"name": "A", "cost": 100, "roas": 200},
            {"name": "B", "cost": 300, "roas": 500},
            {"name": "C", "cost": 200, "roas": 100},
        ]
        result = engine._post_aggregate_sort_limit(data, "cost desc", "campaigns", 2)
        assert len(result) == 2
        assert result[0]["name"] == "B"
        assert result[1]["name"] == "C"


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


class TestExecuteValidation:
    """Testy walidacji parametrów execute() — hardblock na błędne wywołania."""

    @pytest.fixture
    def engine(self):
        client = MagicMock()
        client.account = MagicMock()
        client.account.id = "9999999999"
        return QueryEngine(client=client, store=None)

    def test_unknown_param_order_by(self, engine):
        with pytest.raises(TypeError, match="order_by.*sort"):
            engine.execute(entity="campaigns", order_by="-cost")

    def test_unknown_param_filter_singular(self, engine):
        with pytest.raises(TypeError, match="filter.*filters"):
            engine.execute(entity="campaigns", filter="cost > 0")

    def test_unknown_param_where(self, engine):
        with pytest.raises(TypeError, match="where.*filters"):
            engine.execute(entity="campaigns", where="cost > 0")

    def test_unknown_param_arbitrary(self, engine):
        with pytest.raises(TypeError, match="Nieznane parametry.*foo"):
            engine.execute(entity="campaigns", foo="bar")

    def test_filters_as_dict(self, engine):
        with pytest.raises(TypeError, match="list.*dict"):
            engine.execute(entity="campaigns", filters={"status": "ENABLED"})

    def test_filters_element_not_str(self, engine):
        with pytest.raises(TypeError, match="filters.*str.*int"):
            engine.execute(entity="campaigns", filters=[123])

    def test_filter_dotted_prefix_campaign(self, engine):
        with pytest.raises(ValueError, match="prefix"):
            engine.execute(entity="campaigns", filters=["campaign.status = 'ENABLED'"])

    def test_filter_dotted_prefix_metrics(self, engine):
        with pytest.raises(ValueError, match="prefix"):
            engine.execute(entity="campaigns", filters=["metrics.cost_micros > 0"])

    def test_filter_dotted_prefix_adgroup(self, engine):
        with pytest.raises(ValueError, match="prefix"):
            engine.execute(entity="adgroups", filters=["ad_group.status = 'ENABLED'"])

    def test_filter_derived_roas(self, engine):
        with pytest.raises(ValueError, match="roas.*derived"):
            engine.execute(entity="campaigns", filters=["roas > 500"])

    def test_filter_derived_conv_rate(self, engine):
        with pytest.raises(ValueError, match="conv_rate.*derived"):
            engine.execute(entity="campaigns", filters=["conv_rate > 5"])

    def test_entity_not_in_schema(self, engine):
        with pytest.raises(ValueError, match="SCHEMA"):
            engine.execute(entity="campaign")

    def test_entity_typo_suggestion(self, engine):
        """Błędna encja pokazuje dostępne encje."""
        with pytest.raises(ValueError, match="campaigns"):
            engine.execute(entity="kampanie")

    def test_valid_call_passes(self, engine):
        """Poprawne wywołanie przechodzi walidację (może potem crashnąć na query, ale nie na walidacji)."""
        engine.client.query.return_value = []
        try:
            engine.execute(entity="campaigns", filters=["status = 'ENABLED'", "cost > 0"], days=7)
        except Exception as e:
            # Może crashnąć na cache/query ale NIE na walidacji
            assert not isinstance(e, (TypeError, ValueError)), f"Walidacja nie powinna rzucić: {e}"

    def test_valid_call_no_filters(self, engine):
        """Wywołanie bez filtrów przechodzi."""
        engine.client.query.return_value = []
        try:
            engine.execute(entity="campaigns", days=7)
        except (TypeError, ValueError):
            pytest.fail("Walidacja nie powinna rzucić dla poprawnego wywołania")

    def test_filter_unknown_key_in_entity(self, engine):
        """campaign_name nie istnieje w SCHEMA adgroups — ValueError z listą kluczy."""
        with pytest.raises(ValueError, match="campaign_name.*adgroups"):
            engine.execute(entity="adgroups", filters=["campaign_name LIKE '%Test%'"])

    def test_filter_unknown_key_shows_available(self, engine):
        """Komunikat zawiera dostępne klucze encji."""
        with pytest.raises(ValueError, match="campaign.*name.*status"):
            engine.execute(entity="adgroups", filters=["nonexistent > 0"])
