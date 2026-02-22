"""Testy store — cache, snapshoty, logi + CoreLearner."""

from bdos.core.core_learner import CoreLearner

def test_cache_put_get(store):
    data = [{"name": "Brand", "cost": 100}]
    store.cache_put("111", "SELECT ...", "2025-01-01", "2025-01-31", data)

    entry = store.cache_get("111", "SELECT ...", "2025-01-01", "2025-01-31")
    assert entry is not None
    assert entry.data == data
    assert entry.from_cache is True


def test_cache_miss(store):
    entry = store.cache_get("111", "SELECT ...", "2025-01-01", "2025-01-31")
    assert entry is None


def test_cache_clear(store):
    store.cache_put("111", "Q1", "2025-01-01", "2025-01-31", [{"a": 1}])
    store.cache_put("222", "Q2", "2025-01-01", "2025-01-31", [{"b": 2}])

    store.cache_clear("111")
    assert store.cache_get("111", "Q1", "2025-01-01", "2025-01-31") is None
    assert store.cache_get("222", "Q2", "2025-01-01", "2025-01-31") is not None


def test_cache_stats(store):
    store.cache_put("111", "Q1", "2025-01-01", "2025-01-31", [{"a": 1}, {"b": 2}])
    stats = store.cache_stats()
    assert stats["entries"] == 1
    assert stats["total_rows"] == 2


def test_snapshot_save_get(store):
    metrics = {"cost": 100, "conversions": 10, "cpa": 10}
    store.snapshot_save("111", "campaign", "Brand PL", "2025-W01", metrics)

    result = store.snapshot_get("111", "campaign", "Brand PL", "2025-W01")
    assert result == metrics


def test_snapshot_get_missing(store):
    result = store.snapshot_get("111", "campaign", "Brand PL", "2025-W99")
    assert result is None


def test_log(store):
    store.log("111", "query", "SELECT campaign.name ...", "cli", duration_ms=150)
    store.log("111", "mutate", "budget Brand PL 200", "cli")

    entries = store.log_list("111")
    assert len(entries) == 2
    assert entries[0]["action"] == "mutate"  # najnowsze pierwsze
    assert entries[1]["action"] == "query"


def test_log_filter_action(store):
    store.log("111", "query", "Q1", "cli")
    store.log("111", "mutate", "M1", "cli")
    store.log("111", "query", "Q2", "cli")

    entries = store.log_list("111", action="query")
    assert len(entries) == 2
    assert all(e["action"] == "query" for e in entries)


def test_log_returns_id(store):
    """log() zwraca ID wstawionego wiersza."""
    id1 = store.log("111", "query", "Q1", "cli")
    id2 = store.log("111", "mutate", "M1", "cli")
    assert isinstance(id1, int)
    assert isinstance(id2, int)
    assert id2 > id1


def test_snapshot_get_previous(store):
    """snapshot_get_previous() znajduje najnowszy starszy snapshot diag_*."""
    # Starszy snapshot
    store.snapshot_save("111", "campaigns", "Brand PL",
                        "diag_2026-02-17_30d", {"cost": 100, "cpa": 50})
    # Jeszcze starszy
    store.snapshot_save("111", "campaigns", "Brand PL",
                        "diag_2026-02-10_30d", {"cost": 80, "cpa": 40})
    # Bieżący (nie powinien być zwrócony)
    store.snapshot_save("111", "campaigns", "Brand PL",
                        "diag_2026-02-19_30d", {"cost": 120, "cpa": 60})
    # Snapshot z innym prefixem (nie diag_) — ignorowany
    store.snapshot_save("111", "campaigns", "Brand PL",
                        "pre_op_20260218_120000", {"cost": 110})

    result = store.snapshot_get_previous(
        "111", "campaigns", "Brand PL", "diag_2026-02-19_30d"
    )
    assert result is not None
    assert result["cost"] == 100  # diag_2026-02-17, nie 02-10 ani 02-19


def test_snapshot_get_previous_none(store):
    """snapshot_get_previous() zwraca None gdy brak starszych snapshotów."""
    store.snapshot_save("111", "campaigns", "Brand PL",
                        "diag_2026-02-19_30d", {"cost": 120})

    result = store.snapshot_get_previous(
        "111", "campaigns", "Brand PL", "diag_2026-02-19_30d"
    )
    assert result is None


def test_core_learner_record_and_match(store):
    """CoreLearner: zapis wzorca błędu + matchowanie."""
    cl = CoreLearner(store)
    cl.record("CUSTOM_TIMEOUT_XYZ", "Timeout API", "Spróbuj ponownie.")

    result = cl.match("Received CUSTOM_TIMEOUT_XYZ in response")
    assert result is not None
    assert result["fix"] == "Spróbuj ponownie."


def test_core_learner_seed_patterns(store):
    """CoreLearner: pre-seed istnieje po seed()."""
    cl = CoreLearner(store)
    cl.seed()
    result = cl.match("AUTHORIZATION_ERROR")
    assert result is not None
    assert "Google Ads API" in result["message"]


def test_core_learner_occurrences_increment(store):
    """CoreLearner: ten sam wzorzec inkrementuje licznik."""
    cl = CoreLearner(store)
    cl.record("custom_error", "Błąd", "Fix")
    cl.record("custom_error", "Błąd", "Fix")

    rows = store.sql(
        "SELECT occurrences FROM error_patterns WHERE pattern = 'custom_error'"
    )
    # record: first call creates (occ=1), second increments (occ=2)
    assert rows[0]["occurrences"] == 2


def test_core_learner_match_no_match(store):
    """CoreLearner: brak pasującego wzorca → None."""
    cl = CoreLearner(store)
    result = cl.match("totally unknown error xyz")
    assert result is None


def test_sql(store):
    store.log("111", "query", "test", "cli")
    rows = store.sql("SELECT COUNT(*) as cnt FROM op_log")
    assert rows[0]["cnt"] == 1
