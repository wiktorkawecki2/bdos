"""Testy AccountLearner — logowanie akcji i historia użytkowania konta."""

from datetime import datetime, timedelta

from bdos.engine.learner import AccountLearner, AVAILABLE_ANALYSES


def test_record_and_get_history(store):
    """Zapis akcji + odczyt z historii."""
    learner = AccountLearner(store)
    rid = learner.record("111", "diagnose", detail={"findings": 3})
    assert isinstance(rid, int)

    history = learner.get_history("111")
    assert len(history) == 1
    assert history[0]["action_type"] == "diagnose"
    assert history[0]["detail"]["findings"] == 3


def test_record_full_fields(store):
    """Zapis ze wszystkimi polami."""
    learner = AccountLearner(store)
    learner.record(
        "111", "optimize_negatives",
        entity_type="search_terms", entity_name="Brand PL",
        detail={"keywords_added": ["darmowy"], "count": 1},
        context={"triggered_by": "Marnowanie na frazy"},
        metrics={"cpa": 180, "cost": 5400},
    )

    history = learner.get_history("111")
    assert history[0]["entity_type"] == "search_terms"
    assert history[0]["entity_name"] == "Brand PL"
    assert history[0]["metrics_snapshot"]["cpa"] == 180
    assert history[0]["context"]["triggered_by"] == "Marnowanie na frazy"


def test_history_filter_by_type(store):
    """Filtrowanie historii po action_type."""
    learner = AccountLearner(store)
    learner.record("111", "diagnose")
    learner.record("111", "query")
    learner.record("111", "diagnose")

    history = learner.get_history("111", action_type="diagnose")
    assert len(history) == 2
    assert all(h["action_type"] == "diagnose" for h in history)


def test_history_separate_accounts(store):
    """Konta nie mieszają się."""
    learner = AccountLearner(store)
    learner.record("111", "diagnose")
    learner.record("222", "query")

    assert len(learner.get_history("111")) == 1
    assert len(learner.get_history("222")) == 1


def test_action_counts(store):
    """Liczenie akcji per typ."""
    learner = AccountLearner(store)
    learner.record("111", "diagnose")
    learner.record("111", "diagnose")
    learner.record("111", "query")
    learner.record("111", "optimize_budget")

    counts = learner.get_action_counts("111")
    assert counts["diagnose"] == 2
    assert counts["query"] == 1
    assert counts["optimize_budget"] == 1


def test_last_analysis_dates(store):
    """Daty ostatnich analiz per typ."""
    learner = AccountLearner(store)
    learner.record("111", "diagnose")
    learner.record("111", "analyze_search_terms")
    learner.record("111", "query")  # nie jest analizą

    dates = learner.get_last_analysis_dates("111")
    assert "diagnose" in dates
    assert "analyze_search_terms" in dates
    assert "query" not in dates  # query to nie analiza


def test_suggestions_periodic(store):
    """Sugestia gdy analiza stara > 14 dni."""
    learner = AccountLearner(store)

    # Stara analiza (20 dni temu)
    old_date = (datetime.now() - timedelta(days=20)).isoformat()
    store.conn.execute(
        """INSERT INTO account_actions
           (account_id, action_type, created_at) VALUES (?, ?, ?)""",
        ("111", "analyze_search_terms", old_date)
    )
    store.conn.commit()

    suggestions = learner.get_suggestions("111")
    periodic = [s for s in suggestions if s["priority"] == "medium"]
    assert len(periodic) >= 1

    # Search terms powinny być w sugestiach
    search_terms_suggestion = [
        s for s in periodic if "fraz" in s["title"].lower() or "search" in s["title"].lower()
    ]
    assert len(search_terms_suggestion) >= 1


def test_suggestions_new_capability(store):
    """Sugestia nowej analizy — nigdy nie próbowanej."""
    learner = AccountLearner(store)

    # Zapisz tylko diagnose — reszta nigdy nie robiona
    learner.record("111", "diagnose")

    suggestions = learner.get_suggestions("111")
    new_cap = [s for s in suggestions if s["priority"] == "low"]

    # Powinno być tyle ile jest AVAILABLE_ANALYSES
    assert len(new_cap) == len(AVAILABLE_ANALYSES)


def test_suggestions_sorted_by_priority(store):
    """Sugestie posortowane: medium → low."""
    learner = AccountLearner(store)

    # Stara analiza (da periodic = medium)
    older_date = (datetime.now() - timedelta(days=20)).isoformat()
    store.conn.execute(
        """INSERT INTO account_actions
           (account_id, action_type, created_at) VALUES (?, ?, ?)""",
        ("111", "analyze_search_terms", older_date)
    )
    store.conn.commit()

    suggestions = learner.get_suggestions("111")
    priorities = [s["priority"] for s in suggestions]

    # medium powinien być przed low
    if "medium" in priorities and "low" in priorities:
        assert priorities.index("medium") < priorities.index("low")


def test_get_account_context(store):
    """Kontekst konta — formatowany tekst."""
    learner = AccountLearner(store)
    learner.record("111", "diagnose", detail={"findings": 3})
    learner.record("111", "analyze_search_terms")

    context = learner.get_account_context("111")

    assert "Historia konta" in context
    assert "diagnose" in context
    assert "Sugestie" in context


def test_get_account_context_empty(store):
    """Kontekst dla konta bez historii — same sugestie."""
    learner = AccountLearner(store)
    context = learner.get_account_context("111")
    # Brak historii, ale sugestie "jeszcze nie próbowane" są
    assert "Sugestie" in context
    assert "Historia konta" not in context


def test_action_cleanup(store):
    """Cleanup starych akcji."""
    learner = AccountLearner(store)

    # Stara akcja (7 miesięcy temu)
    old_date = (datetime.now() - timedelta(days=210)).isoformat()
    store.conn.execute(
        """INSERT INTO account_actions
           (account_id, action_type, created_at) VALUES (?, ?, ?)""",
        ("111", "diagnose", old_date)
    )
    # Nowa akcja
    learner.record("111", "query")
    store.conn.commit()

    store.action_cleanup(months=6)

    history = learner.get_history("111", days=365)
    assert len(history) == 1
    assert history[0]["action_type"] == "query"
