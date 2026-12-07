"""Scoring building blocks shared by the baseline models. Pure functions of a Snapshot (P25).

PIT: every function reads `snap.history` (events < cutoff) and `snap.candidates` only. Nothing here
loads data, sees Truth, or keeps state between calls.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from shopback_rec.snapshot import Snapshot


def interaction_counts(snap: Snapshot) -> tuple[list[str], list[str], np.ndarray]:
    """(users, items, X) where X[u, m] = number of events (clicks + orders) of roster user u on candidate m."""
    users, items = list(snap.users), list(snap.candidate_ids)          # items are sorted ids (tie-break order)
    uidx = {u: i for i, u in enumerate(users)}
    iidx = {m: j for j, m in enumerate(items)}
    h = snap.history[snap.history["merchant_id"].isin(iidx)]          # PIT CRITICAL: history only (events < cutoff)
    X = np.zeros((len(users), len(items)))
    np.add.at(X, (h["user_id"].map(uidx).to_numpy(), h["merchant_id"].map(iidx).to_numpy()), 1.0)
    return users, items, X


def popularity(snap: Snapshot, window_days: int | None) -> np.ndarray:
    """Events per candidate merchant in [cutoff - window_days, cutoff); all history if window_days is None."""
    items = list(snap.candidate_ids)
    h = snap.history
    if window_days is not None:
        # PIT CRITICAL: the window ends at the cutoff (history is already < cutoff) and starts window_days before it
        h = h[h["event_timestamp"] >= snap.cutoff - pd.Timedelta(days=window_days)]
    return h["merchant_id"].value_counts().reindex(items, fill_value=0).to_numpy(dtype=float)


def itemknn_scores(X: np.ndarray) -> np.ndarray:
    """Item-kNN collaborative filtering score for every (user, merchant).

    B = 1[X > 0]; sim(j, m) = cosine between merchant columns of B (who used both / sqrt(n_j * n_m)),
    sim(m, m) = 0; score(u, m) = sum of sim(j, m) over the merchants j the user has used.
    """
    B = (X > 0).astype(float)
    norm = np.sqrt(B.sum(axis=0))
    norm[norm == 0] = 1.0                                             # merchants with no history: similarity 0
    sim = (B.T @ B) / np.outer(norm, norm)
    np.fill_diagonal(sim, 0.0)
    return B @ sim
