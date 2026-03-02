"""Testy store — cache."""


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


def test_sql(store):
    store.cache_put("111", "Q1", "2025-01-01", "2025-01-31", [{"a": 1}])
    rows = store._sql("SELECT COUNT(*) as cnt FROM query_cache")
    assert rows[0]["cnt"] == 1
