"""Evaluator: list contract (D7), exclusions (D9), known metric values, slices, oracle ceiling."""
import numpy as np
import pandas as pd
import pytest

from conftest import C, lists_frame
from shopback_rec import config
from shopback_rec.evaluate import ContractError, evaluate, paired_compare
from shopback_rec.sanity import OracleRecommender, RandomRecommender
from shopback_rec.snapshot import build_snapshot

KS = (1, 3, 5)
LISTS = {"U1": ["M2", "M1", "M3", "M6", "M7"],
         "U2": ["M6", "M2", "M1", "M3", "M7"],
         "U4": ["M1", "M2", "M3", "M6", "M7"]}


def _eval(raw, lists=LISTS, rule="announced", **kw):
    snap, truth = build_snapshot(raw, C, rule)
    return evaluate(lists_frame(lists), snap, truth, ks=KS, n_boot=50, **kw)


def test_known_values(raw):
    rep = _eval(raw)
    # any: U1 R={M2,M4} -> 1/2 ; U2 R={M2,M6} -> 1 ; U4 has no positive -> not evaluable
    assert rep.headline("any")["mean"] == pytest.approx(0.75)
    assert rep.headline("order")["mean"] == pytest.approx(0.5)          # U1 {M4} -> 0 ; U2 {M2} -> 1
    d = rep.diagnostics
    assert d["any:n_evaluable"] == 2 and d["any:n_not_evaluable"] == 1
    assert d["any:zero_hit_share@5"] == 0.0 and d["order:zero_hit_share@5"] == pytest.approx(0.5)  # U1 misses M4
    assert d["repeat_slot_share@5"] == pytest.approx(6 / 15)
    assert d["n_new_arrivals"] == 2


def test_positive_slices_use_original_ranks(raw):
    s = _eval(raw).slices.query("relevance == 'any' and dimension == 'positive_type'").set_index("segment")["mean"]
    assert s["repeat"] == pytest.approx(1.0)           # U1 M2 hit, U2 M2 hit
    assert s["discovery"] == pytest.approx(0.5)        # U1 M4 miss, U2 M6 hit
    assert s["cold_merchant"] == pytest.approx(0.5)    # M4, M6 have no history


def test_live_rule_counts_unreachable_positives(raw):  # D16
    lists = {u: [m for m in lst if m != "M4"] for u, lst in LISTS.items()}
    rep = _eval(raw, lists, rule="live")
    assert rep.diagnostics["any:n_unreachable_positives"] == 1          # U1's M4 launches after the cutoff
    ceil = rep.per_user.query("relevance == 'any' and k == 5 and user_id == 'U1'")["ceiling"].item()
    assert ceil == pytest.approx(0.5)


@pytest.mark.parametrize("mutate, msg", [
    (lambda L: {k: v for k, v in L.items() if k != "U4"}, "without a list"),
    (lambda L: {**L, "U9": L["U1"]}, "unexpected users"),
    (lambda L: {**L, "U1": L["U1"][:4]}, "exactly"),
    (lambda L: {**L, "U1": ["M2", "M2", "M3", "M6", "M7"]}, "duplicate"),
    (lambda L: {**L, "U1": ["M5", "M1", "M3", "M6", "M7"]}, "not candidates"),
])
def test_contract_violations_raise_instead_of_padding(raw, mutate, msg):  # D7
    with pytest.raises(ContractError, match=msg):
        _eval(raw, mutate(LISTS))


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_non_finite_scores_rejected(raw, bad):
    snap, truth = build_snapshot(raw, C)
    recs = lists_frame(LISTS).assign(score=1.0)
    recs.loc[0, "score"] = bad
    with pytest.raises(ContractError):
        evaluate(recs, snap, truth, ks=KS, n_boot=10)


def test_repeat_flag_enforced_when_disabled(raw, monkeypatch):  # D3
    monkeypatch.setattr(config, "ALLOW_REPEAT_MERCHANTS", False)
    with pytest.raises(ContractError, match="repeat"):
        _eval(raw)


def test_new_arrivals_scored_zero_shot_with_one_cold_list(raw):  # D17
    cold = lists_frame({config.COLD_USER: ["M2", "M1", "M3", "M6", "M7"]})
    rep = _eval(raw, cold_list=cold)
    na = rep.new_arrivals.query("relevance == 'any'").set_index("user_id")["recall"]
    assert na.to_dict() == {"U3": 1.0, "U5": 1.0}          # U3 -> M1, U5 -> M2, both in the cold list
    assert rep.headline("any")["n_users"] == 2             # arrivals never enter the headline


def test_truth_from_another_fold_is_rejected(raw):  # Codex impl #3
    snap, _ = build_snapshot(raw, C)
    _, feb_truth = build_snapshot(raw, "2026-02-01")
    with pytest.raises(ContractError, match="Truth is for"):
        evaluate(lists_frame(LISTS), snap, feb_truth, ks=KS, n_boot=10)


def test_fractional_ranks_rejected(raw):
    recs = lists_frame(LISTS).astype({"rank": float})
    recs.loc[4, "rank"] = 4.5
    snap, truth = build_snapshot(raw, C)
    with pytest.raises(ContractError, match="integers"):
        evaluate(recs, snap, truth, ks=KS, n_boot=10)


def test_ks_must_include_headline_k(raw):
    snap, truth = build_snapshot(raw, C)
    with pytest.raises(ValueError):
        evaluate(lists_frame({u: l[:3] for u, l in LISTS.items()}), snap, truth, ks=(1, 3), n_boot=10)


def test_missing_relevance_reports_zero_support_instead_of_crashing(raw):
    rep = _eval(raw, relevances=("any",))
    assert rep.headline("order")["n_users"] == 0


def test_repeat_hit_share(raw):
    d = _eval(raw).diagnostics
    assert d["any:n_hits@5"] == 3 and d["any:repeat_hit_share@5"] == pytest.approx(2 / 3)   # U1 M2, U2 M2 repeat; U2 M6 not


def test_slices_count_only_top_k_hits(raw):
    """A positive at rank 6 must not count at the headline K=5 (Codex impl #8)."""
    ten = {u: l + ["M8", "M9", "M10", "M11", "M4"] for u, l in LISTS.items()}
    ten["U2"] = ["M2", "M1", "M3", "M7", "M8", "M6", "M9", "M10", "M11", "M4"]   # U2's discovery M6 at rank 6
    snap, truth = build_snapshot(raw, C)
    rep = evaluate(lists_frame(ten), snap, truth, ks=(1, 3, 5, 10), n_boot=10)
    s = rep.slices.query("relevance == 'any' and dimension == 'positive_type'").set_index("segment")["mean"]
    assert s["discovery"] == 0.0                          # U1 M4 at rank 10, U2 M6 at rank 6: both miss @5


def test_paired_compare_requires_identical_users(raw):
    a, b = _eval(raw), _eval(raw, relevances=("any",))
    assert paired_compare(a, b)["delta"] == 0.0
    b.per_user = b.per_user[b.per_user["user_id"] != "U2"]
    with pytest.raises(ValueError, match="identical"):
        paired_compare(a, b)


def test_oracle_hits_the_ceiling_and_beats_random(raw):  # spec §9.5
    snap, truth = build_snapshot(raw, C)
    reps = {}
    for name, model in {"oracle": OracleRecommender(truth), "random": RandomRecommender(seed=1)}.items():
        model.fit(snap)
        reps[name] = evaluate(model.recommend(snap.users, 5), snap, truth, ks=KS, n_boot=50)
    pu = reps["oracle"].per_user
    assert np.allclose(pu["recall"], pu["ceiling"])
    cmp = paired_compare(reps["oracle"], reps["random"], k=5)
    assert cmp["delta"] >= 0 and cmp["n_users"] == 2


def test_blended_lane_in_report(raw):  # D21
    rep = _eval(raw)
    # any: U1 hits M2 (seen, 1) ; U2 hits M6 (unseen, 3) + M2 (seen, 1) -> mean (1 + 4) / 2
    assert rep.gate("any")["mean"] == pytest.approx(2.5)
    assert rep.headline("any", "value_w1")["mean"] == pytest.approx(1.5)
