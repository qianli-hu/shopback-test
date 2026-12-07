"""PIT-defined diagnostic segments (spec §6, D12). Computed from the Snapshot only.

P04/P06: "distinguish ... whales, minions, stringent customers" -> loosened to two coarse user
dimensions + two positive-level slices "as there are too many categories, easy to overfit".
Thresholds are computed over the cutoff roster (not over evaluable users); ties go to the higher group.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.snapshot import Snapshot, Truth


def user_segments(snap: Snapshot) -> pd.DataFrame:
    """Index = roster user_id; columns: n_events, gmv_90d, activity, value."""
    h = snap.history
    n_events = h.groupby("user_id").size().reindex(snap.users, fill_value=0)
    # PIT CRITICAL: value window ends at the cutoff
    recent = h[(h["event_timestamp"] >= snap.cutoff - pd.Timedelta(days=config.VALUE_WINDOW_DAYS))
               & h["event_type"].eq("order")]
    gmv = recent.groupby("user_id")["order_amount"].sum().reindex(snap.users, fill_value=0.0)

    # thresholds over the whole roster (PIT: roster is known at C; evaluable users are not)
    q1, q2 = n_events.quantile([1 / 3, 2 / 3])
    activity = np.select([n_events >= q2, n_events >= q1], ["heavy", "medium"], "light")
    whale_thr = gmv.quantile(config.WHALE_QUANTILE)
    value = np.select([(gmv > 0) & (gmv >= whale_thr), gmv > 0], ["whale", "buyer"], "non-buyer")

    return pd.DataFrame({"n_events": n_events, "gmv_90d": gmv, "activity": activity, "value": value},
                        index=snap.users)


def positive_flags(snap: Snapshot, truth: Truth) -> pd.DataFrame:
    """Truth labels + is_repeat (pair seen before C) + is_cold_merchant (merchant has no history at C)."""
    seen_pairs = set(zip(snap.history["user_id"], snap.history["merchant_id"]))
    seen_merchants = set(snap.history["merchant_id"])
    lab = truth.labels.copy()
    lab["is_repeat"] = [p in seen_pairs for p in zip(lab["user_id"], lab["merchant_id"])]
    lab["is_cold_merchant"] = ~lab["merchant_id"].isin(seen_merchants)
    return lab
