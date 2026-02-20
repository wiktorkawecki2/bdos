"""Testy pricing — analiza cenowa (Price Panda Pro)."""

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from gads.core.registry import Account
from gads.integrations.pricing import (
    PriceRow,
    PriceChange,
    PriceImpact,
    PriceAnalysisReport,
    PriceValidation,
    ChaoticProduct,
    _parse_float,
    _parse_int,
    _pct_change,
    _classify_price_change,
    _parse_date,
    _aggregate_period,
    _get_value,
    analyze_price_impact,
    validate_price_changes,
    build_report,
    read_current_prices,
    read_price_changes,
)


# ------------------------------------------------------------------ #
#  Parsowanie
# ------------------------------------------------------------------ #

class TestParseFloat:
    def test_plain_number(self):
        assert _parse_float("123.45") == 123.45

    def test_comma_decimal(self):
        assert _parse_float("123,45") == 123.45

    def test_with_currency(self):
        assert _parse_float("123,45 PLN") == 123.45

    def test_with_spaces(self):
        assert _parse_float("1 234,56") == 1234.56

    def test_dash(self):
        assert _parse_float("-") == 0.0

    def test_em_dash(self):
        assert _parse_float("—") == 0.0

    def test_empty_string(self):
        assert _parse_float("") == 0.0

    def test_none(self):
        assert _parse_float(None) == 0.0

    def test_na(self):
        assert _parse_float("n/a") == 0.0

    def test_brak(self):
        assert _parse_float("brak") == 0.0

    def test_int_passthrough(self):
        assert _parse_float(42) == 42.0

    def test_float_passthrough(self):
        assert _parse_float(3.14) == 3.14

    def test_negative(self):
        assert _parse_float("-15.5") == -15.5

    def test_percent_stripped(self):
        assert _parse_float("55%") == 55.0


class TestParseInt:
    def test_plain(self):
        assert _parse_int("42") == 42

    def test_with_decimals_truncated(self):
        assert _parse_int("42.7") == 42

    def test_empty(self):
        assert _parse_int("") == 0

    def test_dash(self):
        assert _parse_int("-") == 0


# ------------------------------------------------------------------ #
#  Helpery
# ------------------------------------------------------------------ #

class TestPctChange:
    def test_increase(self):
        assert _pct_change(100, 150) == 50.0

    def test_decrease(self):
        assert _pct_change(200, 100) == -50.0

    def test_zero_before(self):
        assert _pct_change(0, 100) == 0.0

    def test_no_change(self):
        assert _pct_change(100, 100) == 0.0


class TestClassifyPriceChange:
    def test_promo_start(self):
        assert _classify_price_change(100, 70) == "promo_start"

    def test_promo_end(self):
        assert _classify_price_change(70, 100) == "promo_end"

    def test_small_decrease(self):
        assert _classify_price_change(100, 90) == "price_decrease"

    def test_small_increase(self):
        assert _classify_price_change(100, 110) == "price_increase"


class TestParseDate:
    def test_dot_format(self):
        d = _parse_date("15.01.2026")
        assert d == datetime(2026, 1, 15)

    def test_iso_format(self):
        d = _parse_date("2026-01-15")
        assert d == datetime(2026, 1, 15)

    def test_slash_format(self):
        d = _parse_date("15/01/2026")
        assert d == datetime(2026, 1, 15)

    def test_iso_with_time(self):
        d = _parse_date("2026-02-03 09:23:21")
        assert d == datetime(2026, 2, 3, 9, 23, 21)

    def test_dot_with_time(self):
        d = _parse_date("15.01.2026 14:30:00")
        assert d == datetime(2026, 1, 15, 14, 30, 0)

    def test_invalid(self):
        assert _parse_date("invalid") is None

    def test_empty(self):
        assert _parse_date("") is None

    def test_none(self):
        assert _parse_date(None) is None


class TestGetValue:
    def test_first_key(self):
        assert _get_value({"a": "1", "b": "2"}, "a", "b") == "1"

    def test_fallback_key(self):
        assert _get_value({"b": "2"}, "a", "b") == "2"

    def test_missing(self):
        assert _get_value({"c": "3"}, "a", "b") == ""

    def test_empty_value_skipped(self):
        assert _get_value({"a": "", "b": "2"}, "a", "b") == "2"

    def test_prefix_match(self):
        """Nagłówek 'Cena regularna (PLN)' dopasowany przez prefix 'Cena regularna'."""
        assert _get_value({"Cena regularna (PLN)": "99.99"}, "Cena regularna") == "99.99"

    def test_prefix_match_with_eur(self):
        assert _get_value({"Koszt (EUR)": "5.50"}, "Koszt") == "5.50"

    def test_exact_takes_priority_over_prefix(self):
        row = {"Cena": "10", "Cena regularna (PLN)": "20"}
        assert _get_value(row, "Cena") == "10"


# ------------------------------------------------------------------ #
#  Dataclasses — properties
# ------------------------------------------------------------------ #

class TestPriceRow:
    def _make_row(self, **kwargs):
        defaults = dict(
            item_id="123", title="Produkt", regular_price=100, promo_price=0,
            effective_price=100, conversions=5, conv_value=500,
            clicks=50, impressions=1000, cost=200, roas=250,
            cr=10, last_check="2026-02-01",
        )
        defaults.update(kwargs)
        return PriceRow(**defaults)

    def test_not_on_promo(self):
        row = self._make_row(promo_price=0)
        assert row.is_on_promo is False
        assert row.discount_pct == 0.0

    def test_on_promo(self):
        row = self._make_row(regular_price=100, promo_price=80)
        assert row.is_on_promo is True
        assert row.discount_pct == 20.0

    def test_promo_higher_than_regular(self):
        row = self._make_row(regular_price=80, promo_price=100)
        assert row.is_on_promo is False

    def test_has_performance(self):
        row = self._make_row(clicks=10, cost=50)
        assert row.has_performance is True

    def test_no_performance(self):
        row = self._make_row(clicks=0, cost=0)
        assert row.has_performance is False


class TestPriceChange:
    def test_change_pct(self):
        c = PriceChange(
            item_id="1", title="P", old_price=100, new_price=80,
            change_date="2026-01-15", change_type="promo_start",
        )
        assert c.change_pct == -20.0


class TestPriceImpact:
    def test_roas_change(self):
        pi = PriceImpact(
            item_id="1", title="P", change_date="2026-01-15",
            price_change_pct=-20, change_type="promo_start",
            before_roas=300, after_roas=450,
        )
        assert pi.roas_change_pct == 50.0

    def test_conversions_change(self):
        pi = PriceImpact(
            item_id="1", title="P", change_date="2026-01-15",
            price_change_pct=-10, change_type="price_decrease",
            before_conversions=10, after_conversions=15,
        )
        assert pi.conversions_change_pct == 50.0

    def test_cr_before_after(self):
        pi = PriceImpact(
            item_id="1", title="P", change_date="2026-01-15",
            price_change_pct=-10, change_type="price_decrease",
            before_clicks=100, before_conversions=5,
            after_clicks=100, after_conversions=8,
        )
        assert pi.cr_before == 5.0
        assert pi.cr_after == 8.0

    def test_cr_zero_clicks(self):
        pi = PriceImpact(
            item_id="1", title="P", change_date="2026-01-15",
            price_change_pct=-10, change_type="price_decrease",
            before_clicks=0, after_clicks=0,
        )
        assert pi.cr_before == 0.0
        assert pi.cr_after == 0.0


# ------------------------------------------------------------------ #
#  Walidacja historii zmian cen (KROK 0)
# ------------------------------------------------------------------ #

class TestValidatePriceChanges:
    def _make_change(self, item_id, old, new, date, title="Produkt"):
        return PriceChange(
            item_id=item_id, title=title,
            old_price=old, new_price=new, change_date=date,
            change_type=_classify_price_change(old, new),
        )

    def test_empty_changes(self):
        v = validate_price_changes([])
        assert v.total_changes == 0
        assert v.has_issues is True  # warning: brak historii
        assert any("Brak historii" in w for w in v.warnings)

    def test_basic_stats(self):
        changes = [
            self._make_change("A", 100, 80, "01.01.2026"),
            self._make_change("B", 50, 40, "05.01.2026"),
            self._make_change("A", 80, 100, "10.01.2026"),
        ]
        v = validate_price_changes(changes, lookback_days=60)
        assert v.total_changes == 3
        assert v.unique_products_changed == 2
        assert v.date_range_start == "2026-01-01"
        assert v.date_range_end == "2026-01-10"
        assert v.date_range_days == 9

    def test_detects_many_changes(self):
        """Produkt z >3 zmianami w 30 dni = podejrzany."""
        changes = [
            self._make_change("A", 100, 80, "01.02.2026"),
            self._make_change("A", 80, 100, "05.02.2026"),
            self._make_change("A", 100, 70, "10.02.2026"),
            self._make_change("A", 70, 100, "15.02.2026"),
        ]
        v = validate_price_changes(changes, max_changes_per_product=3, lookback_days=60)
        assert len(v.products_with_many_changes) == 1
        assert v.products_with_many_changes[0].item_id == "A"
        assert v.products_with_many_changes[0].changes_count == 4

    def test_detects_flip_flop(self):
        """Promo→podwyżka→promo = flip-flop (2+ zmiany kierunku)."""
        changes = [
            self._make_change("A", 100, 70, "01.02.2026"),   # promo_start (down)
            self._make_change("A", 70, 100, "05.02.2026"),   # promo_end (up)
            self._make_change("A", 100, 65, "10.02.2026"),   # promo_start (down)
        ]
        v = validate_price_changes(changes, lookback_days=60)
        assert len(v.flip_flop_products) == 1
        assert "promo" in v.flip_flop_products[0].pattern
        assert "podwyżka" in v.flip_flop_products[0].pattern

    def test_no_flip_flop_for_consistent_direction(self):
        """Spadek→spadek→spadek = nie flip-flop."""
        changes = [
            self._make_change("A", 100, 80, "01.02.2026"),   # promo_start
            self._make_change("A", 80, 70, "10.02.2026"),    # price_decrease
            self._make_change("A", 70, 50, "15.02.2026"),    # promo_start
        ]
        v = validate_price_changes(changes, lookback_days=60)
        assert len(v.flip_flop_products) == 0

    def test_detects_short_promo(self):
        """Promo trwająca < 7 dni = podejrzane."""
        changes = [
            self._make_change("A", 100, 70, "01.02.2026"),   # promo_start
            self._make_change("A", 70, 100, "04.02.2026"),   # promo_end (3 dni!)
        ]
        v = validate_price_changes(changes, min_promo_days=7, lookback_days=60)
        assert len(v.short_promos) == 1
        assert v.short_promos[0].days_span == 3
        assert "3 dni" in v.short_promos[0].pattern

    def test_no_short_promo_for_normal_duration(self):
        """Promo trwająca >= 7 dni = OK."""
        changes = [
            self._make_change("A", 100, 70, "01.02.2026"),   # promo_start
            self._make_change("A", 70, 100, "15.02.2026"),   # promo_end (14 dni)
        ]
        v = validate_price_changes(changes, min_promo_days=7, lookback_days=60)
        assert len(v.short_promos) == 0

    def test_short_history_warning(self):
        """Historia < 14 dni = ostrzeżenie."""
        changes = [
            self._make_change("A", 100, 80, "15.02.2026"),
            self._make_change("B", 50, 40, "18.02.2026"),
        ]
        v = validate_price_changes(changes, lookback_days=60)
        assert any("za mało" in w for w in v.warnings)

    def test_has_issues_false_when_clean(self):
        """Czysta historia = brak problemów."""
        changes = [
            self._make_change("A", 100, 80, "01.01.2026"),
            self._make_change("B", 50, 40, "15.01.2026"),
        ]
        v = validate_price_changes(changes, lookback_days=60)
        assert v.has_issues is False

    def test_lookback_filter(self):
        """Zmiany starsze niż lookback_days nie są analizowane."""
        changes = [
            self._make_change("A", 100, 80, "01.01.2026"),   # stare
            self._make_change("A", 80, 100, "05.01.2026"),   # stare
            self._make_change("A", 100, 70, "10.01.2026"),   # stare
            self._make_change("A", 70, 100, "15.01.2026"),   # stare
            self._make_change("B", 50, 40, "15.02.2026"),    # świeże
        ]
        v = validate_price_changes(changes, max_changes_per_product=3, lookback_days=30)
        # 4 zmiany A są starsze niż 30 dni od latest (Feb 15)
        assert len(v.products_with_many_changes) == 0

    def test_filters_micro_changes(self):
        """Mikrozmiany < 5% (szum walutowy) odrzucane, nie analizowane."""
        changes = [
            self._make_change("A", 100, 99, "01.02.2026"),    # -1% → szum
            self._make_change("A", 99, 101, "05.02.2026"),    # +2% → szum
            self._make_change("A", 101, 98, "10.02.2026"),    # -3% → szum
            self._make_change("A", 98, 100, "15.02.2026"),    # +2% → szum
            self._make_change("B", 100, 70, "15.02.2026"),    # -30% → znacząca
        ]
        v = validate_price_changes(changes, min_change_pct=5.0, lookback_days=60)
        assert v.total_changes == 5
        assert v.significant_changes == 1  # tylko B
        assert v.filtered_out_count == 4   # 4 mikrozmiany A
        assert v.unique_products_changed == 1  # tylko B
        # A ma 4 zmiany, ale wszystkie < 5% → nie wykryte jako chaotyczne
        assert len(v.products_with_many_changes) == 0
        assert any("szum walutowy" in w for w in v.warnings)

    def test_min_change_pct_custom(self):
        """Można ustawić inny próg filtrowania."""
        changes = [
            self._make_change("A", 100, 92, "01.02.2026"),    # -8%
            self._make_change("B", 100, 85, "15.02.2026"),    # -15%
        ]
        # Próg 10% → A odpada, B zostaje
        v = validate_price_changes(changes, min_change_pct=10.0, lookback_days=60)
        assert v.significant_changes == 1
        assert v.filtered_out_count == 1


# ------------------------------------------------------------------ #
#  Aggregate period
# ------------------------------------------------------------------ #

class TestAggregatePeriod:
    def test_splits_before_after(self):
        """Point-to-point: nearest snapshot before pivot vs nearest after pivot+days_after."""
        pivot = datetime(2026, 1, 15)
        daily = [
            {"Item ID": "A", "Data": "14.01.2026", "Kliknięcia": "10", "Koszt": "50",
             "Konwersje": "2", "Wartość konwersji": "200"},
            # Po zmianie — min. 7 dni po pivocie (Jan 22+)
            {"Item ID": "A", "Data": "23.01.2026", "Kliknięcia": "15", "Koszt": "70",
             "Konwersje": "3", "Wartość konwersji": "300"},
            {"Item ID": "B", "Data": "14.01.2026", "Kliknięcia": "5", "Koszt": "25",
             "Konwersje": "1", "Wartość konwersji": "100"},
        ]
        before, after = _aggregate_period(daily, "A", pivot)
        # Nearest before pivot (Jan 8–14) → Jan 14
        assert before["clicks"] == 10
        assert before["cost"] == 50.0
        # Nearest after pivot+7 (Jan 22–29) → Jan 23
        assert after["clicks"] == 15
        assert after["cost"] == 70.0

    def test_takes_nearest_snapshot(self):
        """Gdy jest kilka snapshotów przed/po — bierze najbliższy."""
        pivot = datetime(2026, 1, 15)
        daily = [
            {"Item ID": "A", "Data": "09.01.2026", "Kliknięcia": "5", "Koszt": "30",
             "Konwersje": "1", "Wartość konwersji": "100"},
            {"Item ID": "A", "Data": "13.01.2026", "Kliknięcia": "10", "Koszt": "50",
             "Konwersje": "2", "Wartość konwersji": "200"},
            {"Item ID": "A", "Data": "22.01.2026", "Kliknięcia": "20", "Koszt": "80",
             "Konwersje": "4", "Wartość konwersji": "400"},
            {"Item ID": "A", "Data": "25.01.2026", "Kliknięcia": "25", "Koszt": "100",
             "Konwersje": "5", "Wartość konwersji": "500"},
        ]
        before, after = _aggregate_period(daily, "A", pivot)
        # Nearest before: Jan 13 (not Jan 9)
        assert before["clicks"] == 10
        assert before["cost"] == 50.0
        # Nearest after (Jan 22+): Jan 22 (not Jan 25)
        assert after["clicks"] == 20
        assert after["cost"] == 80.0

    def test_no_after_snapshot_in_window(self):
        """Brak snapshotu po zmianie = puste metryki."""
        pivot = datetime(2026, 1, 15)
        daily = [
            {"Item ID": "A", "Data": "14.01.2026", "Kliknięcia": "10", "Koszt": "50",
             "Konwersje": "2", "Wartość konwersji": "200"},
            # Jan 16 — za wcześnie (< pivot+7)
            {"Item ID": "A", "Data": "16.01.2026", "Kliknięcia": "15", "Koszt": "70",
             "Konwersje": "3", "Wartość konwersji": "300"},
        ]
        before, after = _aggregate_period(daily, "A", pivot)
        assert before["clicks"] == 10
        assert after["clicks"] == 0  # brak snapshotu w oknie [Jan 22, Jan 29]

    def test_empty_daily(self):
        pivot = datetime(2026, 1, 15)
        before, after = _aggregate_period([], "A", pivot)
        assert before["clicks"] == 0
        assert after["clicks"] == 0


# ------------------------------------------------------------------ #
#  Analiza price impact
# ------------------------------------------------------------------ #

class TestAnalyzePriceImpact:
    def test_basic_impact(self):
        """Point-to-point: bierze najbliższy snapshot przed/po zmianie ceny."""
        changes = [
            PriceChange("A", "Produkt A", 100, 80, "15.01.2026", "promo_start"),
        ]
        daily = [
            {"Item ID": "A", "Data": "12.01.2026", "Kliknięcia": "20", "Koszt": "100",
             "Konwersje": "4", "Wartość konwersji": "400"},
            # Snapshot po zmianie — min. 7 dni po pivocie
            {"Item ID": "A", "Data": "23.01.2026", "Kliknięcia": "30", "Koszt": "110",
             "Konwersje": "7", "Wartość konwersji": "700"},
        ]
        impacts = analyze_price_impact(changes, daily)
        assert len(impacts) == 1
        assert impacts[0].item_id == "A"
        # Nearest before Jan 15 = Jan 12
        assert impacts[0].before_clicks == 20
        assert impacts[0].before_cost == 100.0
        # Nearest after Jan 22 = Jan 23
        assert impacts[0].after_clicks == 30
        assert impacts[0].after_cost == 110.0

    def test_skip_small_change(self):
        """Zmiany < 3% = szum, ignoruj."""
        changes = [
            PriceChange("A", "P", 100, 98, "15.01.2026", "price_decrease"),
        ]
        impacts = analyze_price_impact(changes, [])
        assert len(impacts) == 0

    def test_skip_low_clicks(self):
        """Min. 5 kliknięć w przynajmniej jednym okresie."""
        changes = [
            PriceChange("A", "P", 100, 70, "15.01.2026", "promo_start"),
        ]
        daily = [
            {"Item ID": "A", "Data": "14.01.2026", "Kliknięcia": "2", "Koszt": "10",
             "Konwersje": "0", "Wartość konwersji": "0"},
            {"Item ID": "A", "Data": "23.01.2026", "Kliknięcia": "3", "Koszt": "15",
             "Konwersje": "0", "Wartość konwersji": "0"},
        ]
        impacts = analyze_price_impact(changes, daily)
        assert len(impacts) == 0

    def test_empty_changes(self):
        impacts = analyze_price_impact([], [])
        assert impacts == []


# ------------------------------------------------------------------ #
#  Integracja (mock sheets)
# ------------------------------------------------------------------ #

def _make_account(**kwargs):
    defaults = dict(
        alias="test", name="Test", id="111", currency="PLN",
        configured=True, price_sheet_id="abc123",
    )
    defaults.update(kwargs)
    return Account(**defaults)


class TestReadCurrentPrices:
    @patch("gads.integrations.pricing.read_sheet_as_dicts")
    def test_parses_rows(self, mock_read):
        mock_read.return_value = [
            {
                "Item ID": "SKU-001",
                "Tytuł produktu": "Buty sportowe",
                "Cena regularna": "199,99 PLN",
                "Cena promocyjna": "149,99 PLN",
                "Cena efektywna": "149,99 PLN",
                "Konwersje (45 dni)": "12",
                "Wartość konwersji": "1 799,88 PLN",
                "Kliknięcia": "234",
                "Wyświetlenia": "5 678",
                "Koszt": "456,78 PLN",
                "ROAS": "394%",
                "CR (%)": "5,13%",
                "Ostatnie sprawdzenie": "2026-02-19",
            }
        ]
        acc = _make_account()
        reg = None  # nie potrzebujemy bo mockujemy read_sheet_as_dicts
        prices = read_current_prices(acc, reg)
        assert len(prices) == 1
        p = prices[0]
        assert p.item_id == "SKU-001"
        assert p.title == "Buty sportowe"
        assert p.regular_price == 199.99
        assert p.promo_price == 149.99
        assert p.is_on_promo is True
        assert p.clicks == 234
        assert p.has_performance is True

    @patch("gads.integrations.pricing.read_sheet_as_dicts")
    def test_empty_sheet(self, mock_read):
        mock_read.return_value = []
        acc = _make_account()
        prices = read_current_prices(acc, None)
        assert prices == []

    @patch("gads.integrations.pricing.read_sheet_as_dicts")
    def test_skips_rows_without_id(self, mock_read):
        mock_read.return_value = [
            {"Tytuł produktu": "Bez ID", "Cena regularna": "99"},
        ]
        acc = _make_account()
        prices = read_current_prices(acc, None)
        assert prices == []


class TestReadPriceChanges:
    @patch("gads.integrations.pricing.read_sheet_as_dicts")
    def test_parses_changes(self, mock_read):
        mock_read.return_value = [
            {
                "Item ID": "SKU-001",
                "Tytuł produktu": "Buty",
                "Stara cena": "199,99",
                "Nowa cena": "149,99",
                "Data zmiany": "15.02.2026",
            }
        ]
        acc = _make_account()
        changes = read_price_changes(acc, None)
        assert len(changes) == 1
        assert changes[0].change_type == "promo_start"  # -25%

    @patch("gads.integrations.pricing.read_sheet_as_dicts")
    def test_skips_zero_prices(self, mock_read):
        mock_read.return_value = [
            {"Item ID": "X", "Stara cena": "0", "Nowa cena": "0", "Data zmiany": "01.01.2026"},
        ]
        acc = _make_account()
        changes = read_price_changes(acc, None)
        assert changes == []


# ------------------------------------------------------------------ #
#  Edge cases
# ------------------------------------------------------------------ #

class TestEdgeCases:
    def test_no_price_sheet_id(self):
        acc = _make_account(price_sheet_id=None)
        with pytest.raises(ValueError, match="arkusza cenowego"):
            read_current_prices(acc, None)

    @patch("gads.integrations.pricing.read_sheet_as_dicts")
    @patch("gads.integrations.pricing.read_current_prices")
    @patch("gads.integrations.pricing.read_price_changes")
    @patch("gads.integrations.pricing.read_daily_history")
    def test_build_report_empty(self, mock_daily, mock_changes, mock_prices, mock_dicts):
        mock_prices.return_value = []
        mock_changes.return_value = []
        mock_daily.return_value = []
        acc = _make_account()
        report = build_report(acc, None)
        assert report.total_products == 0
        assert report.products_on_promo == 0
        assert report.top_performers == []
