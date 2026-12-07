"""Exact-instant boundary tests for every PIT comparison (P12: "you sure this is < not <=?").

Convention everywhere: half-open windows [start, end) on naive second-precision timestamps; cutoffs are midnight.
"""
from dataclasses import replace

import pandas as pd
import pytest

from conftest import C, _events, _merchants
from shopback_rec import config
from shopback_rec.data import LeakageError, load_all
from shopback_rec.runner import access_for
from shopback_rec.snapshot import build_snapshot, training_origins


def _write_raw(tmp_path, events: pd.DataFrame) -> None:
    m = _merchants()
    m["launch_date"] = "2024-01-01"                      # keep the launch check out of the way
    m.to_csv(tmp_path / "merchants.csv", index=False)
    events.to_csv(tmp_path / "interactions.csv", date_format="%Y-%m-%dT%H:%M:%S", index=False)


def test_access_lock_excludes_event_at_exact_boundary(tmp_path):
    """data.py: interactions < visible_until. An event at exactly 2026-04-01 00:00:00 is April (val)."""
    ev = _events().iloc[:2].copy()
    ev["event_timestamp"] = pd.to_datetime(["2026-03-31 23:59:59", "2026-04-01 00:00:00"])
    ev["merchant_id"] = "M1"
    ev["sku_id"] = "M1-S01"
    ev["event_type"], ev["order_amount"] = "click", None
    _write_raw(tmp_path, ev)
    raw = load_all(access="train", raw_dir=tmp_path, strict=False)   # fixture ids are short; only truncation matters
    assert list(raw.interactions["event_timestamp"]) == [pd.Timestamp("2026-03-31 23:59:59")]


def test_history_and_labels_partition_the_timeline(raw):
    """No event is in both history and labels; none in [C, C+H) is lost."""
    snap, truth = build_snapshot(raw, C)
    ev = raw.interactions
    in_window = ev[(ev["event_timestamp"] >= C) & (ev["event_timestamp"] < C + config.HORIZON)]
    assert len(snap.history) + len(in_window) == int((ev["event_timestamp"] < C + config.HORIZON).sum())
    assert int(truth.labels[["n_clicks", "n_orders"]].to_numpy().sum()) == len(in_window)


def test_candidate_launch_boundaries(raw):
    """announced: launch_date < C+H (a merchant launching ON Apr 1 is not available in March).
    live: launch_date < C (a merchant launching ON the cutoff day is excluded: conservative)."""
    extra = pd.DataFrame({"merchant_id": ["MC", "MH"], "category": "Food", "base_cashback_rate": 0.05,
                          "launch_date": pd.to_datetime(["2026-03-01", "2026-04-01"])})
    raw2 = replace(raw, merchants=pd.concat([raw.merchants, extra], ignore_index=True))
    announced, _ = build_snapshot(raw2, C, "announced")
    live, _ = build_snapshot(raw2, C, "live")
    assert "MC" in set(announced.candidate_ids) and "MH" not in set(announced.candidate_ids)
    assert "MC" not in set(live.candidate_ids)


def test_label_window_needs_full_access(raw):
    """snapshot: horizon_end > visible_until -> refuse; == is allowed (labels are < horizon_end)."""
    build_snapshot(replace(raw, visible_until=pd.Timestamp("2026-04-01")), C)          # equal: OK
    with pytest.raises(LeakageError):
        build_snapshot(replace(raw, visible_until=pd.Timestamp("2026-03-31 23:59:59")), C)


def test_runner_access_boundary():
    """runner: horizon_end <= visible_until. Cutoff Mar 1 (labels end Apr 1) fits train access exactly."""
    assert access_for("2026-03-01") == "train"
    assert access_for("2026-04-01") == "val"
    for bad in ("2026-03-02", "2026-03-01 06:00", pd.Timestamp("2026-03-01", tz="UTC")):   # month-start, naive only
        with pytest.raises(ValueError):
            access_for(bad)


def test_training_origin_boundary():
    """origin + H <= eval_cutoff: the Mar 1 origin (labels end exactly Apr 1) is allowed for eval at Apr 1."""
    assert training_origins("2026-04-01")[-1] == pd.Timestamp("2026-03-01")
    assert pd.Timestamp("2026-04-01") not in training_origins("2026-04-01")
