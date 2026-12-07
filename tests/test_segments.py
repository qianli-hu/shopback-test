"""PIT segments (D12): thresholds over the roster, value window ends at the cutoff."""
from conftest import C
from shopback_rec.segments import positive_flags, user_segments
from shopback_rec.snapshot import build_snapshot


def test_user_segments(raw):
    snap, _ = build_snapshot(raw, C)
    seg = user_segments(snap)
    # n_events: U1=4, U2=2, U4=1 -> roster terciles 1.67 / 2.67
    assert seg["activity"].to_dict() == {"U1": "heavy", "U2": "medium", "U4": "light"}
    # 90-day GMV before C: U1=40, U2=300, U4=0 -> p90 over roster = 248
    assert seg["value"].to_dict() == {"U1": "buyer", "U2": "whale", "U4": "non-buyer"}


def test_segments_ignore_horizon_spend(raw):
    snap, _ = build_snapshot(raw, C)
    assert user_segments(snap).loc["U2", "gmv_90d"] == 300.0     # the 50 spent in March is not counted


def test_positive_flags(raw):
    snap, truth = build_snapshot(raw, C)
    f = positive_flags(snap, truth).set_index(["user_id", "merchant_id"])
    assert f.loc[("U1", "M2"), "is_repeat"] and not f.loc[("U1", "M4"), "is_repeat"]
    assert f.loc[("U1", "M4"), "is_cold_merchant"] and f.loc[("U2", "M6"), "is_cold_merchant"]
    assert not f.loc[("U2", "M2"), "is_cold_merchant"]
