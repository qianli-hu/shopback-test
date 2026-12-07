"""PIT gate: exact boundaries, roster, new arrivals, candidate rules, access guard, training origins."""
from dataclasses import replace

import pandas as pd
import pytest

from conftest import C
from shopback_rec.data import LeakageError
from shopback_rec.snapshot import build_snapshot, build_training_folds, earliest_allowed_origin, training_origins


def test_event_at_exact_cutoff_is_a_label_not_history(raw):
    snap, truth = build_snapshot(raw, C)
    assert snap.history["event_timestamp"].max() == pd.Timestamp("2026-02-28 23:59:59")
    assert ((truth.labels.user_id == "U1") & (truth.labels.merchant_id == "M2")).any()


def test_horizon_is_half_open(raw):
    _, truth = build_snapshot(raw, C)
    # 03-31 23:59:59 is in, 04-01 00:00:00 is out
    assert ((truth.labels.user_id == "U2") & (truth.labels.merchant_id == "M2")).any()
    assert not ((truth.labels.user_id == "U1") & (truth.labels.merchant_id == "M3")).any()


def test_roster_is_known_at_cutoff_and_new_arrivals_are_separate(raw):
    snap, truth = build_snapshot(raw, C)
    assert list(snap.users) == ["U1", "U2", "U4"]
    assert list(truth.new_arrivals) == ["U3", "U5"]


def test_relevance_definitions(raw):
    _, truth = build_snapshot(raw, C)
    assert truth.relevant("any") == {"U1": {"M2", "M4"}, "U2": {"M2", "M6"}, "U3": {"M1"}, "U5": {"M2"}}
    assert truth.relevant("order") == {"U1": {"M4"}, "U2": {"M2"}}


def test_candidate_rules(raw):
    announced, _ = build_snapshot(raw, C, "announced")   # D2
    live, _ = build_snapshot(raw, C, "live")             # D16
    assert "M4" in set(announced.candidate_ids) and "M5" not in set(announced.candidate_ids)
    assert "M4" not in set(live.candidate_ids)


def test_refuses_cutoff_whose_labels_exceed_access(raw):  # D11
    with pytest.raises(LeakageError):
        build_snapshot(replace(raw, visible_until=pd.Timestamp("2026-03-15")), C)


def test_cutoff_must_be_midnight(raw):
    with pytest.raises(ValueError):
        build_snapshot(raw, "2026-03-01 06:00")


def test_training_origins_are_expanding_and_end_before_eval_cutoff():  # D13, D15
    assert earliest_allowed_origin() == pd.Timestamp("2025-09-01")
    origins = training_origins("2026-04-01")
    assert origins[0] == pd.Timestamp("2025-09-01") and origins[-1] == pd.Timestamp("2026-03-01")
    assert len(origins) == 7
    assert training_origins("2026-05-01")[-1] == pd.Timestamp("2026-04-01")   # D14: May refit includes April
    with pytest.raises(ValueError):
        training_origins("2026-04-01", earliest_origin="2025-07-01")


def test_categorical_ids_cannot_carry_future_ids(raw):  # Codex impl #4
    cat = replace(raw, interactions=raw.interactions.astype({"user_id": "category", "merchant_id": "category"}))
    snap, _ = build_snapshot(cat, C)
    assert not isinstance(snap.history["user_id"].dtype, pd.CategoricalDtype)
    assert "U3" not in set(snap.history["user_id"])


def test_each_training_fold_ignores_events_after_its_own_origin(raw):  # Codex impl #7
    folds = build_training_folds(raw, "2026-04-01", earliest_origin="2026-01-01", candidate_rule="live")
    for snap, _ in folds:
        assert snap.candidate_rule == "live"
        cut = replace(raw, interactions=raw.interactions[raw.interactions["event_timestamp"] < snap.cutoff])
        again, _ = build_snapshot(cut, snap.cutoff, "live")
        pd.testing.assert_frame_equal(snap.history, again.history)


def test_training_folds_are_built_at_their_own_origin(raw):  # D13 (Codex C-4)
    folds = build_training_folds(raw, "2026-04-01", earliest_origin="2026-01-01")
    assert [s.cutoff for s, _ in folds] == list(pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"]))
    for snap, truth in folds:
        assert snap.history.empty or snap.history["event_timestamp"].max() < snap.cutoff
        assert truth.horizon_end <= pd.Timestamp("2026-04-01")
