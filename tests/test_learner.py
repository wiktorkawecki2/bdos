"""Testy AccountLearner — uczenie się z historii konta."""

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


def test_build_insights_gaps(store):
    """Wykrywanie luk — analiza nigdy nie robiona."""
    learner = AccountLearner(store)
    # Zapisz jedną analizę
    learner.record("111", "analyze_search_terms")

    learner.build_insights("111")

    insights = learner.get_insights("111")
    gap_keys = [i["insight_key"] for i in insights if i["category"] == "gap"]

    # Search terms była robiona — nie powinna być w lukach
    assert "gap_analyze_search_terms" not in gap_keys
    # Inne analizy nigdy nie robione — powinny być
    assert "gap_analyze_geo" in gap_keys
    assert "gap_analyze_quality_score" in gap_keys


def test_build_insights_patterns(store):
    """Wykrywanie powtarzających się sekwencji."""
    learner = AccountLearner(store)

    # Symuluj 4 sesje z tym samym wzorcem: diagnose → analyze_search_terms
    # Każda sesja rozdzielona przerwą > 30 min
    base = datetime.now() - timedelta(days=10)
    for i in range(4):
        session_start = base + timedelta(hours=i * 2)
        store.conn.execute(
            """INSERT INTO account_actions
               (account_id, action_type, created_at) VALUES (?, ?, ?)""",
            ("111", "diagnose", session_start.isoformat())
        )
        store.conn.execute(
            """INSERT INTO account_actions
               (account_id, action_type, created_at) VALUES (?, ?, ?)""",
            ("111", "analyze_search_terms",
             (session_start + timedelta(minutes=5)).isoformat())
        )
    store.conn.commit()

    learner.build_insights("111")

    insights = learner.get_insights("111")
    pattern_insights = [i for i in insights if i["category"] == "pattern"]
    assert len(pattern_insights) >= 1

    # Sprawdź czy znaleziono nasz wzorzec
    found = any(
        "diagnose" in (i.get("evidence") or {}).get("sequence", [])
        and "analyze_search_terms" in (i.get("evidence") or {}).get("sequence", [])
        for i in pattern_insights
    )
    assert found, f"Nie znaleziono wzorca diagnose→analyze_search_terms: {pattern_insights}"


def test_build_insights_thresholds(store):
    """Uczenie się progów reakcji z metryk."""
    learner = AccountLearner(store)

    # Kilka optymalizacji z metrykami CPA
    for cpa in [180, 200, 220, 190]:
        learner.record(
            "111", "optimize_negatives",
            entity_type="search_terms",
            metrics={"cpa": cpa, "cost": 5000},
        )

    learner.build_insights("111")

    insights = learner.get_insights("111")
    threshold_insights = [i for i in insights if i["category"] == "threshold"]
    assert len(threshold_insights) >= 1

    # Powinien znaleźć próg CPA
    cpa_threshold = [
        i for i in threshold_insights
        if "cpa" in i["insight_key"].lower()
    ]
    assert len(cpa_threshold) >= 1


def test_build_insights_no_actions(store):
    """Build insights bez żadnych akcji — nie powinien wyrzucić błędu."""
    learner = AccountLearner(store)
    learner.build_insights("111")  # nie powinien crashować
    insights = learner.get_insights("111")
    assert insights == []


def test_suggestions_periodic(store):
    """Sugestia periodic_review gdy analiza stara > 14 dni."""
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
    periodic = [s for s in suggestions if s["suggestion_type"] == "periodic_review"]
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
    new_cap = [s for s in suggestions if s["suggestion_type"] == "new_capability"]

    # Powinno być tyle ile jest AVAILABLE_ANALYSES
    assert len(new_cap) == len(AVAILABLE_ANALYSES)


def test_suggestions_follow_up(store):
    """Follow-up po optymalizacji z ostatnich dni."""
    learner = AccountLearner(store)

    # Optymalizacja 5 dni temu
    old_date = (datetime.now() - timedelta(days=5)).isoformat()
    store.conn.execute(
        """INSERT INTO account_actions
           (account_id, action_type, entity_name, created_at) VALUES (?, ?, ?, ?)""",
        ("111", "optimize_negatives", "Brand PL", old_date)
    )
    store.conn.commit()

    suggestions = learner.get_suggestions("111")
    follow_ups = [s for s in suggestions if s["suggestion_type"] == "follow_up"]
    assert len(follow_ups) >= 1
    assert follow_ups[0]["priority"] == "high"


def test_suggestions_no_follow_up_for_fresh_action(store):
    """Brak follow-up dla akcji < 3 dni temu (za wcześnie)."""
    learner = AccountLearner(store)

    # Optymalizacja 1 dzień temu
    yesterday = (datetime.now() - timedelta(days=1)).isoformat()
    store.conn.execute(
        """INSERT INTO account_actions
           (account_id, action_type, entity_name, created_at) VALUES (?, ?, ?, ?)""",
        ("111", "optimize_negatives", "Brand PL", yesterday)
    )
    store.conn.commit()

    suggestions = learner.get_suggestions("111")
    follow_ups = [s for s in suggestions if s["suggestion_type"] == "follow_up"]
    assert len(follow_ups) == 0


def test_suggestions_sorted_by_priority(store):
    """Sugestie posortowane: high → medium → low."""
    learner = AccountLearner(store)

    # Optymalizacja 5 dni temu (da follow-up = high)
    old_date = (datetime.now() - timedelta(days=5)).isoformat()
    store.conn.execute(
        """INSERT INTO account_actions
           (account_id, action_type, entity_name, created_at) VALUES (?, ?, ?, ?)""",
        ("111", "optimize_negatives", "Brand PL", old_date)
    )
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

    # high powinien być przed medium i low
    if "high" in priorities and "medium" in priorities:
        assert priorities.index("high") < priorities.index("medium")


def test_get_account_context(store):
    """Kontekst konta — formatowany tekst."""
    learner = AccountLearner(store)
    learner.record("111", "diagnose", detail={"findings": 3})
    learner.record("111", "analyze_search_terms")
    learner.record("111", "optimize_negatives",
                   entity_type="search_terms",
                   metrics={"cpa": 200, "cost": 5000})

    context = learner.get_account_context("111")

    assert "Historia konta" in context
    assert "diagnose" in context
    assert "Sugestie" in context


def test_get_account_context_empty(store):
    """Kontekst dla konta bez historii — sugestie nowych analiz."""
    learner = AccountLearner(store)
    context = learner.get_account_context("111")
    # Bez historii nie ma sekcji "Historia konta", ale są sugestie nowych analiz
    assert "Historia konta" not in context
    assert "Sugestie" in context
    assert "jeszcze nie próbowane" in context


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
