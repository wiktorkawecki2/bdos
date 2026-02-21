"""Testy GaqlValidator — walidacja GAQL przed wysłaniem do API."""

from bdos.engine.gaql_validator import GaqlValidator, GaqlIssue


def _validator():
    return GaqlValidator()


def test_valid_gaql_no_issues():
    """Poprawny GAQL → pusta lista."""
    gaql = (
        "SELECT campaign.name, campaign.status, metrics.cost_micros "
        "FROM campaign "
        "WHERE campaign.status = 'ENABLED' "
        "AND segments.date DURING LAST_30_DAYS"
    )
    issues = _validator().validate(gaql)
    assert issues == []


def test_where_not_in_select():
    """Pole w WHERE bez SELECT → error."""
    gaql = (
        "SELECT campaign.name "
        "FROM campaign "
        "WHERE campaign.status = 'ENABLED'"
    )
    issues = _validator().validate(gaql)
    errors = [i for i in issues if i.code == "WHERE_NOT_IN_SELECT"]
    assert len(errors) == 1
    assert "campaign.status" in errors[0].message


def test_segments_date_exempt():
    """segments.date w WHERE nie wymaga SELECT."""
    gaql = (
        "SELECT campaign.name, metrics.clicks "
        "FROM campaign "
        "WHERE segments.date DURING LAST_7_DAYS"
    )
    issues = _validator().validate(gaql)
    assert not any(i.code == "WHERE_NOT_IN_SELECT" for i in issues)


def test_ne_operator():
    """!= → error."""
    gaql = (
        "SELECT campaign.name, campaign.status "
        "FROM campaign "
        "WHERE campaign.status != 'PAUSED'"
    )
    issues = _validator().validate(gaql)
    errors = [i for i in issues if i.code == "UNSUPPORTED_NE"]
    assert len(errors) == 1


def test_or_operator():
    """OR → error."""
    gaql = (
        "SELECT campaign.name, campaign.status "
        "FROM campaign "
        "WHERE campaign.status = 'ENABLED' OR campaign.status = 'PAUSED'"
    )
    issues = _validator().validate(gaql)
    errors = [i for i in issues if i.code == "UNSUPPORTED_OR"]
    assert len(errors) == 1


def test_micros_low_value_warning():
    """cost_micros > 100 (podejrzanie mało) → warning."""
    gaql = (
        "SELECT campaign.name, metrics.cost_micros "
        "FROM campaign "
        "WHERE metrics.cost_micros > 100"
    )
    issues = _validator().validate(gaql)
    warnings = [i for i in issues if i.code == "SUSPICIOUS_MICROS"]
    assert len(warnings) == 1


def test_micros_correct_no_warning():
    """cost_micros > 100000000 → OK."""
    gaql = (
        "SELECT campaign.name, metrics.cost_micros "
        "FROM campaign "
        "WHERE metrics.cost_micros > 100000000"
    )
    issues = _validator().validate(gaql)
    warnings = [i for i in issues if i.code == "SUSPICIOUS_MICROS"]
    assert len(warnings) == 0


def test_multiple_issues():
    """Wiele błędów naraz."""
    gaql = (
        "SELECT campaign.name "
        "FROM campaign "
        "WHERE campaign.status != 'PAUSED' "
        "OR metrics.cost_micros > 50"
    )
    issues = _validator().validate(gaql)
    codes = {i.code for i in issues}
    assert "UNSUPPORTED_NE" in codes
    assert "UNSUPPORTED_OR" in codes


def test_no_where_clause():
    """GAQL bez WHERE → OK."""
    gaql = "SELECT campaign.name FROM campaign"
    issues = _validator().validate(gaql)
    assert issues == []
