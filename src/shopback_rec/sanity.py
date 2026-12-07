"""Sanity bounds for the evaluator, NOT models (spec §9.5).

- OracleRecommender reads Truth, so it must hit the recall ceiling. That checks the metric code end to end.
- RandomRecommender is the floor.
Neither may ever be reported as a recommender.
"""
from __future__ import annotations

import zlib
from typing import Sequence

import numpy as np
import pandas as pd

from shopback_rec.snapshot import Snapshot, Truth


def _frame(rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "merchant_id", "rank"])


class OracleRecommender:
    name = "oracle (sanity only: reads Truth)"

    def __init__(self, truth: Truth):
        self._truth = truth

    def fit(self, snap: Snapshot) -> None:
        self._cands = sorted(snap.candidate_ids)
        self._roster = set(snap.users)
        lab = self._truth.labels[self._truth.labels["merchant_id"].isin(set(self._cands))].copy()
        lab["n_events"] = lab["n_clicks"] + lab["n_orders"]
        lab = lab.sort_values(["user_id", "n_orders", "n_events", "merchant_id"], ascending=[True, False, False, True])
        self._best = lab.groupby("user_id")["merchant_id"].agg(list).to_dict()

    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame:
        rows = []
        for u in user_ids:
            best = self._best.get(u, []) if u in self._roster else []   # unknown users: identical fill list
            chosen = set(best[:k])
            lst = best[:k] + [m for m in self._cands if m not in chosen][: k - len(chosen)]
            rows += [(u, m, r) for r, m in enumerate(lst, start=1)]
        return _frame(rows)


class RandomRecommender:
    name = "random (sanity floor)"

    def __init__(self, seed: int = 0):
        self.seed = seed

    def fit(self, snap: Snapshot) -> None:
        self._cands = np.array(sorted(snap.candidate_ids))
        self._roster = set(snap.users)

    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame:
        rows = []
        for u in user_ids:
            key = zlib.crc32(u.encode()) if u in self._roster else 0          # unknown users share one list
            picks = np.random.default_rng([self.seed, key]).choice(len(self._cands), size=k, replace=False)
            rows += [(u, self._cands[i], r) for r, i in enumerate(picks, start=1)]
        return _frame(rows)
