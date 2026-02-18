"""Testy store — cache, snapshoty, logi."""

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
    store.log("111", "mutate", "budget Brand PL 200", "mcp")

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


def test_sql(store):
    store.log("111", "query", "test", "cli")
    rows = store.sql("SELECT COUNT(*) as cnt FROM op_log")
    assert rows[0]["cnt"] == 1
