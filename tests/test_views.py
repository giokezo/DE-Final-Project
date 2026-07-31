from pathlib import Path

VIEWS_SQL = Path("migrations/0005_create_views.sql").read_text()


def test_all_four_static_views_are_defined():
    for view in (
        "v_avg_similarity_per_source",
        "v_avg_alogp_deviation",
        "v_next_most_similar",
        "v_avg_similarity_grouped",
    ):
        assert view in VIEWS_SQL


def test_grouped_view_uses_grouping_sets_and_no_union():
    lowered = VIEWS_SQL.lower()
    assert "grouping sets" in lowered
    assert "union" not in lowered


def test_grouped_view_replaces_aggregation_nulls_with_total():
    assert "'TOTAL'" in VIEWS_SQL


def test_next_most_similar_uses_window_functions():
    lowered = VIEWS_SQL.lower()
    assert "lead(" in lowered
    assert "nth_value(" in lowered
