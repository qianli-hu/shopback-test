"""Exploration slot for new merchants (D25, P33): hand-verified behaviour, edge cases, PIT checks.

Fixture at C = 2026-03-01: M4 launches 2026-03-15 and has no history -> the new merchant.
Active = >= 3 events in [2026-01-30, 2026-03-01): U1 has 3 (02-01, 02-20, 02-28 23:59:59); U2 has 1; U4 has 0.
"""
from dataclasses import replace

import pandas as pd
import pytest

from conftest import C
from shopback_rec import config
from shopback_rec.data import load_all
from shopback_rec.evaluate import evaluate
from shopback_rec.models.baseline import RepeatKnnBaseline, baseline_model
from shopback_rec.pit import assert_future_invariant
from shopback_rec.snapshot import build_snapshot
from test_baseline import _add_events, _lists


def _fit(raw, cutoff=C, rule="announced"):
    snap, truth = build_snapshot(raw, cutoff, rule)
    return baseline_model().fit(snap), snap, truth


def test_baseline_model_is_the_agreed_configuration():
    m = baseline_model()
    assert (m.n_repeat, m.new_source, m.explore_new_merchants) == (3, "knn", True)
    assert RepeatKnnBaseline().explore_new_merchants is False            # off unless asked for


def test_active_user_gets_the_new_merchant_at_rank_5(raw):
    model, snap, _ = _fit(raw)
    lists, recs = _lists(model, list(snap.users))
    assert lists["U1"] == ["M1", "M2", "M3", "M10", "M4"]                 # M4 replaces the weakest new slot
    assert list(recs[recs.user_id == "U1"]["source"]) == ["repeat"] * 3 + ["new", "explore"]
    assert lists["U2"] == ["M2", "M3", "M1", "M10", "M11"]               # 1 recent event: not active, unchanged
    assert lists["U4"] == ["M1", "M2", "M3", "M10", "M11"]               # no recent events: unchanged
    assert "explore" not in set(recs[recs.user_id.isin(["U2", "U4"])]["source"])


def test_unknown_users_get_no_exploration_slot(raw):
    model, _, _ = _fit(raw)
    lists, recs = _lists(model, [config.COLD_USER])
    assert lists[config.COLD_USER] == ["M1", "M2", "M3", "M10", "M11"] and set(recs["source"]) == {"cold"}


def test_lists_stay_valid_and_pass_the_evaluator(raw):
    model, snap, truth = _fit(raw)
    recs = model.recommend(list(snap.users), 10)
    assert (recs.groupby("user_id")["merchant_id"].nunique() == 10).all()
    assert (recs[recs["source"] == "explore"]["rank"] == config.EXPLORE_RANK).all()
    rep = evaluate(recs, snap, truth, cold_list=model.recommend([config.COLD_USER], 10), n_boot=20)
    # U1 engaged with M4 in March (an order): the exploration slot produces a new-merchant hit worth 3
    assert rep.per_user.query("user_id == 'U1' and relevance == 'any' and k == 5")["value_w3"].item() == 4.0


def test_short_lists_have_no_exploration_slot(raw):
    model, snap, _ = _fit(raw)
    assert "explore" not in set(model.recommend(list(snap.users), 4)["source"])


def test_activity_window_boundaries(raw):
    """U2 has 1 recent event. Two more at exactly C - 30d make U2 active; one second earlier does not."""
    inside = _add_events(raw, [("U2", "M3", "click", "2026-01-30 00:00:00", None)] * 2)
    outside = _add_events(raw, [("U2", "M3", "click", "2026-01-29 23:59:59", None)] * 2)
    assert _lists(_fit(inside)[0], ["U2"])[0]["U2"][4] == "M4"
    assert "M4" not in _lists(_fit(outside)[0], ["U2"])[0]["U2"]


def test_only_merchants_launching_on_or_after_the_cutoff_count_as_new(raw):
    """M10 launched in 2024 and simply has no events: it is not a 'new merchant' and is never the exploration pick."""
    model, snap, _ = _fit(raw)
    recs = model.recommend(list(snap.users), 10)
    assert set(recs[recs["source"] == "explore"]["merchant_id"]) == {"M4"}


def test_earliest_launch_wins_and_ties_break_by_id(raw):
    extra = pd.DataFrame({"merchant_id": ["MA", "MB", "MC"], "category": "Food", "base_cashback_rate": [0.2, 0.01, 0.05],
                          "launch_date": pd.to_datetime(["2026-03-05", "2026-03-02", "2026-03-02"])})
    raw2 = replace(raw, merchants=pd.concat([raw.merchants, extra], ignore_index=True))
    assert _lists(_fit(raw2)[0], ["U1"])[0]["U1"][4] == "MB"             # 03-02 beats 03-05 and 03-15; MB < MC


def test_new_merchant_with_history_is_not_an_exploration_pick(raw):
    """Once a merchant has any event before the cutoff, kNN can see it: no exploration slot for it."""
    extra = pd.DataFrame({"merchant_id": ["MZ"], "category": ["Food"], "base_cashback_rate": [0.05],
                          "launch_date": pd.to_datetime(["2026-02-20"])})
    raw2 = replace(raw, merchants=pd.concat([raw.merchants, extra], ignore_index=True))
    raw2 = _add_events(raw2, [("U2", "MZ", "click", "2026-02-25 10:00:00", None)])
    recs = _fit(raw2)[0].recommend(["U1"], 10)
    assert set(recs[recs["source"] == "explore"]["merchant_id"]) == {"M4"}


def test_no_new_merchants_means_no_change(raw):
    """Under the 'live' rule M4 is not a candidate; at an earlier cutoff it is not announced yet."""
    for cutoff, rule in ((C, "live"), ("2026-02-01", "announced")):
        snap, _ = build_snapshot(raw, cutoff, rule)
        a = baseline_model().fit(snap).recommend(list(snap.users), 5)
        b = RepeatKnnBaseline(n_repeat=3).fit(snap).recommend(list(snap.users), 5)
        pd.testing.assert_frame_equal(a, b)


def test_future_events_cannot_change_who_is_active_or_what_is_new(raw):
    # a burst of U2 events at exactly the cutoff must not make U2 "active"; events on M4 after the cutoff must not matter
    raw2 = _add_events(raw, [("U2", "M4", "order", "2026-03-01 00:00:00", 50.0)] * 5)
    pd.testing.assert_frame_equal(_fit(raw)[0].recommend(["U1", "U2", "U4"], 10), _fit(raw2)[0].recommend(["U1", "U2", "U4"], 10))
    assert_future_invariant(baseline_model, raw, C, k=10)


def test_real_train_folds_have_no_new_merchants_so_lists_are_unchanged():
    raw = load_all()
    assert raw.access == "train"
    for cutoff in config.TRAIN_CUTOFFS:
        snap, _ = build_snapshot(raw, cutoff)
        a = baseline_model().fit(snap).recommend(list(snap.users), 10)
        b = RepeatKnnBaseline(n_repeat=3).fit(snap).recommend(list(snap.users), 10)
        pd.testing.assert_frame_equal(a, b)
    assert_future_invariant(baseline_model, raw, "2026-03-01", k=config.K_MAX)
