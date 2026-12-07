"""Baseline model (repeat top-3 + item-kNN new): hand-verified lists, edge cases, PIT checks (P25).

Fixture at C = 2026-03-01 (see conftest). Candidates (sorted): M1 M10 M11 M2 M3 M4 M6 M7 M8 M9.
History counts: U1 {M1: 2, M2: 1, M3: 1} · U2 {M2: 1, M3: 1} · U4 {M1: 1}. 90-day popularity: M1 3, M2 2, M3 2.
Item-kNN: cos(M1, M2) = cos(M1, M3) = 1/sqrt(2*2) = 0.5 (only U1 used both); cos(M2, M3) = 1.
"""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from conftest import C, _events
from shopback_rec import config
from shopback_rec.data import LeakageError, load_all
from shopback_rec.evaluate import evaluate
from shopback_rec.models.baseline import RepeatKnnBaseline
from shopback_rec.models.components import interaction_counts, itemknn_scores, popularity
from shopback_rec.pit import assert_future_invariant
from shopback_rec.runner import fit_and_recommend
from shopback_rec.snapshot import build_snapshot


def _lists(model, users, k=5):
    recs = model.recommend(users, k)
    return recs.sort_values(["user_id", "rank"]).groupby("user_id")["merchant_id"].agg(list).to_dict(), recs


def _fit(raw, **kw):
    snap, truth = build_snapshot(raw, C)
    return RepeatKnnBaseline(**kw).fit(snap), snap, truth


def _add_events(raw, rows):
    extra = pd.DataFrame(rows, columns=["user_id", "merchant_id", "event_type", "event_timestamp", "order_amount"])
    extra["event_timestamp"] = pd.to_datetime(extra["event_timestamp"])
    extra["event_id"] = [f"X{i:03d}" for i in range(len(extra))]
    extra["sku_id"] = extra["merchant_id"] + "-S01"
    return replace(raw, interactions=pd.concat([raw.interactions, extra[raw.interactions.columns]], ignore_index=True))


# ---- hand-verified behaviour -------------------------------------------------------------------

def test_hand_computed_lists(raw):
    model, snap, _ = _fit(raw)
    lists, recs = _lists(model, list(snap.users))
    assert lists == {
        "U1": ["M1", "M2", "M3", "M10", "M11"],      # 3 repeat (count 2, then 1/1 tie -> id) + new (no signal -> id)
        "U2": ["M2", "M3", "M1", "M10", "M11"],      # only 2 known -> 3 new slots; M1 has kNN score 0.5 + 0.5
        "U4": ["M1", "M2", "M3", "M10", "M11"],      # 1 known -> 4 new; M2, M3 tie at 0.5 -> popularity tie -> id
    }
    src = recs.set_index(["user_id", "rank"])["source"]
    assert list(src["U1"]) == ["repeat"] * 3 + ["new"] * 2
    assert list(src["U2"]) == ["repeat"] * 2 + ["new"] * 3
    score = recs.set_index(["user_id", "merchant_id"])["component_score"]
    assert score[("U2", "M1")] == pytest.approx(1.0) and score[("U1", "M1")] == 2.0


def test_components_hand_values(raw):
    snap, _ = build_snapshot(raw, C)
    users, items, X = interaction_counts(snap)
    S = itemknn_scores(X)
    assert S[users.index("U4"), items.index("M2")] == pytest.approx(0.5)
    assert S[users.index("U2"), items.index("M1")] == pytest.approx(1.0)
    assert S[:, items.index("M4")].sum() == 0                       # merchant with no history: no CF signal
    assert dict(zip(items, popularity(snap, 90)))["M1"] == 3


def test_passes_the_evaluator_contract(raw):
    model, snap, truth = _fit(raw)
    rep = evaluate(model.recommend(list(snap.users), 5), snap, truth, cold_list=model.recommend([config.COLD_USER], 5),
                   ks=(1, 3, 5), n_boot=20)
    # any: U1 {M2, M4} -> hit M2 (seen, 1) ; U2 {M2, M6} -> hit M2 (seen, 1)  => gate (w = 3) = 1.0
    assert rep.gate("any")["mean"] == pytest.approx(1.0)
    assert set(rep.new_arrivals["user_id"]) == {"U3", "U5"}


# ---- edge cases ----------------------------------------------------------------------------------

def test_unknown_users_share_the_popularity_list(raw):
    model, _, _ = _fit(raw)
    lists, recs = _lists(model, ["U3", "someone-else", config.COLD_USER])
    assert lists["U3"] == lists["someone-else"] == lists[config.COLD_USER] == ["M1", "M2", "M3", "M10", "M11"]
    assert set(recs["source"]) == {"cold"}


def test_only_top_n_repeat_known_merchants_are_listed(raw):
    """A user with 4 known merchants: the 4th (least used) is NOT in the list; the slots go to new merchants."""
    raw2 = _add_events(raw, [("U1", "M6", "click", "2026-02-10 10:00:00", None),
                             ("U1", "M2", "click", "2026-02-11 10:00:00", None),
                             ("U1", "M3", "click", "2026-02-12 10:00:00", None)])   # U1: M1 2, M2 2, M3 2, M6 1
    model, snap, _ = _fit(raw2)
    lists, recs = _lists(model, ["U1"])
    assert lists["U1"][:3] == ["M1", "M2", "M3"] and "M6" not in lists["U1"]
    assert list(recs["source"]) == ["repeat"] * 3 + ["new"] * 2


def test_new_slots_never_contain_known_merchants_and_lists_are_unique(raw):
    model, snap, _ = _fit(raw)
    recs = model.recommend(list(snap.users), 10)
    seen = set(zip(snap.history["user_id"], snap.history["merchant_id"]))
    new = recs[recs["source"] == "new"]
    assert not any(p in seen for p in zip(new["user_id"], new["merchant_id"]))
    assert not recs.duplicated(["user_id", "merchant_id"]).any()
    assert (recs.groupby("user_id").size() == 10).all()


def test_known_merchants_reappear_only_when_the_catalog_runs_out(raw):
    raw2 = _add_events(raw, [("U1", m, "click", "2026-02-10 10:00:00", None) for m in ("M6", "M7", "M8", "M9", "M10", "M11")])
    model, snap, _ = _fit(raw2)                                       # U1 knows 9 of 10 candidates
    recs = model.recommend(["U1"], 10)
    assert list(recs["source"]) == ["repeat"] * 3 + ["new"] + ["repeat_overflow"] * 6
    assert recs["merchant_id"].nunique() == 10


@pytest.mark.parametrize("n_repeat, new_source, expected_u1", [
    (0, "knn", ["M10", "M11", "M4", "M6", "M7"]),                    # pure discovery: no known merchants
    (5, "popularity", ["M1", "M2", "M3", "M10", "M11"]),             # pure repeat, popularity fill
    (0, "popularity", ["M10", "M11", "M4", "M6", "M7"]),
])
def test_configurations(raw, n_repeat, new_source, expected_u1):
    model, _, _ = _fit(raw, n_repeat=n_repeat, new_source=new_source)
    assert _lists(model, ["U1"])[0]["U1"] == expected_u1


@pytest.mark.parametrize("kw", [{"n_repeat": -1}, {"n_repeat": 2.5}, {"new_source": "als"}])
def test_invalid_parameters(kw):
    with pytest.raises(ValueError):
        RepeatKnnBaseline(**kw)


def test_k_larger_than_catalog_raises(raw):
    model, _, _ = _fit(raw)
    with pytest.raises(ValueError):
        model.recommend(["U1"], 11)


def test_deterministic(raw):
    a, snap, _ = _fit(raw)
    b, _, _ = _fit(raw)
    pd.testing.assert_frame_equal(a.recommend(list(snap.users), 5), b.recommend(list(snap.users), 5))


# ---- PIT checks ----------------------------------------------------------------------------------

def test_event_at_exact_cutoff_is_ignored(raw):
    base, snap, _ = _fit(raw)
    raw2 = _add_events(raw, [("U4", "M9", "order", "2026-03-01 00:00:00", 99.0)] * 5)
    again, _, _ = _fit(raw2)
    pd.testing.assert_frame_equal(base.recommend(list(snap.users), 10), again.recommend(list(snap.users), 10))


def test_event_one_second_before_cutoff_is_used(raw):
    raw2 = _add_events(raw, [("U4", "M9", "click", "2026-02-28 23:59:59", None)])
    model, _, _ = _fit(raw2)
    assert "M9" in _lists(model, ["U4"])[0]["U4"][:2]                 # now a known merchant -> repeat slot


def test_popularity_window_boundaries(raw):
    """Window = [C - 90d, C): 2025-12-01 00:00:00 is in, one second earlier is out."""
    raw2 = _add_events(raw, [("U4", "M7", "click", "2025-12-01 00:00:00", None),
                             ("U4", "M8", "click", "2025-11-30 23:59:59", None)])
    snap, _ = build_snapshot(raw2, C)
    pop = dict(zip(snap.candidate_ids, popularity(snap, 90)))
    assert pop["M7"] == 1 and pop["M8"] == 0
    assert dict(zip(snap.candidate_ids, popularity(snap, None)))["M8"] == 1


def test_future_perturbation_on_fixture(raw):
    for kw in ({}, {"n_repeat": 5, "new_source": "popularity"}, {"n_repeat": 0}):
        assert_future_invariant(lambda: RepeatKnnBaseline(**kw), raw, C, k=5)


def test_model_does_not_modify_its_snapshot(raw):
    snap, _ = build_snapshot(raw, C)
    before = snap.history.copy()
    RepeatKnnBaseline().fit(snap).recommend(list(snap.users), 5)
    pd.testing.assert_frame_equal(snap.history, before)


def test_candidates_only_and_launch_rule(raw):
    """M5 launches after the horizon -> never recommended. Under the 'live' rule M4 (launches in-horizon) is excluded too."""
    for rule, banned in (("announced", {"M5"}), ("live", {"M4", "M5"})):
        snap, _ = build_snapshot(raw, C, rule)
        recs = RepeatKnnBaseline().fit(snap).recommend(list(snap.users), len(snap.candidates))
        assert banned.isdisjoint(recs["merchant_id"])


# ---- real data, train period only (D11) ----------------------------------------------------------

@pytest.fixture(scope="module")
def train_raw():
    raw = load_all()
    assert raw.access == "train" and raw.interactions["event_timestamp"].max() < config.VAL_CUTOFF
    return raw


def test_future_perturbation_on_real_train_data(train_raw):
    """Delete / scramble / flood every event >= 2026-02-01: the lists for 2,400+ users must be identical."""
    assert_future_invariant(RepeatKnnBaseline, train_raw, "2026-02-01", k=config.K_MAX)


def test_real_fold_through_the_production_path(train_raw):
    snap, truth = build_snapshot(train_raw, "2026-03-01")
    recs, cold = fit_and_recommend(RepeatKnnBaseline(), train_raw, snap, config.K_MAX)
    rep = evaluate(recs, snap, truth, cold_list=cold, n_boot=50)
    assert rep.diagnostics["any:n_evaluable"] > 1500
    top5 = recs[recs["rank"] <= 5]
    assert top5.groupby("user_id")["source"].agg(lambda s: (s == "repeat").sum()).max() <= 3
    assert recs["merchant_id"].isin(set(snap.candidate_ids)).all()


def test_val_fold_is_unreachable_from_train_access(train_raw):
    with pytest.raises(LeakageError):
        build_snapshot(train_raw, config.VAL_CUTOFF)


def test_popularity_reference_gives_everyone_the_same_list(raw):
    from shopback_rec.models.baseline import PopularityRecommender
    snap, _ = build_snapshot(raw, C)
    lists, _ = _lists(PopularityRecommender().fit(snap), ["U1", "U4", config.COLD_USER])
    assert lists["U1"] == lists["U4"] == lists[config.COLD_USER] == ["M1", "M2", "M3", "M10", "M11"]
    assert_future_invariant(PopularityRecommender, raw, C, k=5)
