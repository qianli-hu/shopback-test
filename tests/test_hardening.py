"""Codex impl review v0.6 hardening: schema projection, input isolation, outcome fingerprints, edge cases."""
from dataclasses import replace

import pandas as pd
import pytest

from conftest import C, lists_frame
from shopback_rec import config, data
from shopback_rec.data import LeakageError, load_external
from shopback_rec.evaluate import evaluate, paired_compare, validate_ks
from shopback_rec.pit import assert_future_invariant
from shopback_rec.runner import fit_and_recommend
from shopback_rec.sanity import RandomRecommender
from shopback_rec.snapshot import build_snapshot

LISTS = {"U1": ["M2", "M1", "M3", "M6", "M7"], "U2": ["M6", "M2", "M1", "M3", "M7"], "U4": ["M1", "M2", "M3", "M6", "M7"]}


def test_future_only_sku_not_in_snapshot_metadata(raw):
    cat = replace(raw, interactions=raw.interactions.assign(
        sku_id=raw.interactions["sku_id"].where(raw.interactions["event_timestamp"] < C, "FUTURE-SKU")).astype({"sku_id": "category"}))
    snap, _ = build_snapshot(cat, C)
    assert not isinstance(snap.history["sku_id"].dtype, pd.CategoricalDtype)
    assert "FUTURE-SKU" not in set(snap.history["sku_id"])


class _Vandal(RandomRecommender):
    """Mutates its Snapshot in place during fit."""
    def fit(self, snap):
        snap.history.loc[:, "merchant_id"] = "M1"
        super().fit(snap)


def test_model_mutation_cannot_change_evaluator_inputs(raw):
    snap, truth = build_snapshot(raw, C)
    before = snap.history.copy()
    fit_and_recommend(_Vandal(seed=0), raw, snap, 5)
    pd.testing.assert_frame_equal(snap.history, before)


def test_paired_compare_rejects_different_outcomes(raw):
    snap, truth = build_snapshot(raw, C)
    a = evaluate(lists_frame(LISTS), snap, truth, ks=(1, 3, 5), n_boot=10)
    lab = truth.labels.copy()
    lab.loc[lab["user_id"].eq("U2") & lab["merchant_id"].eq("M6"), "merchant_id"] = "M7"
    b = evaluate(lists_frame(LISTS), snap, replace(truth, labels=lab), ks=(1, 3, 5), n_boot=10)
    with pytest.raises(ValueError, match="fingerprint"):
        paired_compare(a, b)


def test_empty_truth_reports_zero_support(raw):
    snap, truth = build_snapshot(raw, C)
    empty = replace(truth, labels=truth.labels.iloc[0:0])
    rep = evaluate(lists_frame(LISTS), snap, empty, ks=(1, 3, 5), n_boot=10)
    assert rep.headline("any")["n_users"] == 0


@pytest.mark.parametrize("ks", [(5, 5), (0, 5), (1.5, 5), (1, 3)])
def test_invalid_ks_rejected(ks):
    with pytest.raises(ValueError):
        validate_ks(ks)


def test_external_as_of_guard_at_equality(tmp_path, monkeypatch):
    pd.DataFrame({"user_id": ["U1"], "merchant_id": ["M1"]}).to_csv(tmp_path / "toy.csv", index=False)
    monkeypatch.setitem(config.EXTERNAL_AS_OF, "toy", pd.Timestamp("2026-03-01"))
    with pytest.raises(LeakageError):
        load_external("toy", "2026-03-01", raw_dir=tmp_path)          # as_of == cutoff: refused
    assert len(load_external("toy", "2026-04-01", raw_dir=tmp_path)) == 1   # strictly older: allowed


def test_scores_must_respect_tie_policy(raw):
    snap, truth = build_snapshot(raw, C)
    recs = lists_frame(LISTS).assign(score=1.0)          # all tied -> merchant_id must ascend within each list
    with pytest.raises(Exception, match="ties by merchant_id"):
        evaluate(recs, snap, truth, ks=(1, 3, 5), n_boot=10)
    ok = lists_frame({u: sorted(l) for u, l in LISTS.items()}).assign(score=1.0)
    evaluate(ok, snap, truth, ks=(1, 3, 5), n_boot=10)


class _Stateful(RandomRecommender):
    """Keeps state across instances (a cross-run cache): output drifts from run to run."""
    calls = 0

    def fit(self, snap):
        _Stateful.calls += 1
        self.seed = _Stateful.calls
        super().fit(snap)


def test_state_kept_across_runs_is_caught(raw):
    with pytest.raises(LeakageError):
        assert_future_invariant(_Stateful, raw, C, k=5)


class _SupervisedSpy(RandomRecommender):
    supervised = True
    earliest_origin = "2026-01-01"
    folds_seen: list = []

    def fit(self, snap, folds):
        _SupervisedSpy.folds_seen = [(s.cutoff, t.horizon_end, s.candidate_rule) for s, t in folds]
        super().fit(snap)


def test_supervised_models_receive_own_origin_folds(raw):  # D13 via the production path
    snap, _ = build_snapshot(raw, "2026-04-01", "live")
    fit_and_recommend(_SupervisedSpy(), raw, snap, 5)
    seen = _SupervisedSpy.folds_seen
    assert [c for c, _, _ in seen] == list(pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"]))
    assert all(end <= pd.Timestamp("2026-04-01") and rule == "live" for _, end, rule in seen)
