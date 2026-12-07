"""Implicit-feedback ALS collaborative filtering as an independent retrieval component (P17, D20).

Hu, Koren & Volinsky (2008), "Collaborative Filtering for Implicit Feedback Datasets":
    preference p_ui = 1[r_ui > 0],  confidence c_ui = 1 + alpha * r_ui,
    minimise  sum_ui c_ui (p_ui - x_u . y_i)^2 + reg (|x_u|^2 + |y_i|^2)
solved exactly by alternating least squares (each step is a closed-form ridge solve).

PIT (D13, rule-based class): everything is computed from `snap.history` (events < cutoff) and
`snap.candidates`. The component never sees Truth or raw data. Unknown users get one cold list (D17).
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.snapshot import Snapshot

OUTPUT_COLUMNS = ["snapshot_date", "user_id", "merchant_id", "cf_score", "cf_rank"]


class ImplicitALSRetriever:
    """Fit on one Snapshot; `retrieve()` returns ranked candidates per user; `recommend()` is the eval contract."""

    name = "implicit-als"

    def __init__(self, factors: int = 32, reg: float = 0.1, alpha: float = 10.0, iterations: int = 15,
                 order_weight: float = 1.0, shrinkage: float = 5.0, exclude_known: bool = False,
                 seed: int = config.SEED):
        self.factors, self.reg, self.alpha, self.iterations = factors, reg, alpha, iterations
        self.order_weight = order_weight        # an order counts this many clicks in r_ui
        self.shrinkage = shrinkage              # kappa in alpha_u = n_u / (n_u + kappa) (D7 smooth blend)
        self.exclude_known = exclude_known      # DECISION D19: True = discovery track (no known merchants)
        self.seed = seed

    # ---- fit ---------------------------------------------------------------------------------
    def fit(self, snap: Snapshot) -> "ImplicitALSRetriever":
        self.snapshot_date = snap.cutoff
        self.users = list(snap.users)
        self.items = list(snap.candidate_ids)                     # sorted merchant ids (tie-break order)
        self._uidx = {u: i for i, u in enumerate(self.users)}
        iidx = {m: j for j, m in enumerate(self.items)}

        # PIT CRITICAL: the interaction matrix is built from snap.history only (events < cutoff)
        h = snap.history[snap.history["merchant_id"].isin(iidx)]
        w = np.where(h["event_type"].eq("order"), self.order_weight, 1.0)
        R = np.zeros((len(self.users), len(self.items)))
        np.add.at(R, (h["user_id"].map(self._uidx).to_numpy(), h["merchant_id"].map(iidx).to_numpy()), w)
        self._known = R > 0                                       # user has history with the merchant
        self._n_user = R.sum(axis=1)

        X, Y = self._als(R)
        cf = X @ Y.T                                               # users x items

        # cold-start: popularity prior from history (same snapshot, same PIT rule)
        pop = R.sum(axis=0)
        self._cold_items = pop == 0                                # merchants with no history: CF cannot score them
        prior = pop / pop.max() if pop.max() > 0 else pop
        self._prior = prior

        # D7 smooth blend: thin users lean on the prior; both terms rank-normalised to [0, 1] per user
        a = (self._n_user / (self._n_user + self.shrinkage))[:, None]
        self._scores = a * _rank_normalise(cf) + (1 - a) * _rank_normalise(np.tile(prior, (len(self.users), 1)))
        self._scores[:, self._cold_items] = -1.0                   # below the [0, 1] range: always ranked last
        return self

    def _als(self, R: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        rng = np.random.default_rng(self.seed)                     # deterministic factors
        P = (R > 0).astype(float)
        C1 = self.alpha * R                                        # c_ui - 1
        X = rng.normal(scale=0.01, size=(R.shape[0], self.factors))
        Y = rng.normal(scale=0.01, size=(R.shape[1], self.factors))
        for _ in range(self.iterations):
            X = self._solve(Y, C1, P)
            Y = self._solve(X, C1.T, P.T)
        return X, Y

    def _solve(self, Y: np.ndarray, C1: np.ndarray, P: np.ndarray) -> np.ndarray:
        """x_u = (Y'Y + Y'(C_u - I)Y + reg I)^-1 Y' C_u p_u, batched over all rows."""
        k = Y.shape[1]
        base = Y.T @ Y + self.reg * np.eye(k)
        b = ((1.0 + C1) * P) @ Y
        out = np.empty((C1.shape[0], k))
        for s in range(0, C1.shape[0], 256):                      # chunked: Y'(C_u - I)Y for 256 rows at a time
            c = C1[s:s + 256]
            A = base[None] + (Y.T[None] * c[:, None, :]) @ Y
            out[s:s + 256] = np.linalg.solve(A, b[s:s + 256, :, None])[..., 0]
        return out

    # ---- outputs -------------------------------------------------------------------------------
    def _cold_list_scores(self) -> np.ndarray:
        """Scores for a user unknown at the cutoff: popularity prior only (zero-shot, D17)."""
        return self._prior.copy()

    def retrieve(self, top_n: int | None = 100) -> pd.DataFrame:
        """snapshot_date, user_id, merchant_id, cf_score, cf_rank for every roster user (top_n per user)."""
        S = self._scores.copy()
        order = _rank_order(S, self._cold_items, self._known if self.exclude_known else None)
        n = order.shape[1] if top_n is None else min(top_n, order.shape[1])
        rows_u = np.repeat(np.arange(len(self.users)), n)
        cols = order[:, :n].ravel()
        valid = cols >= 0
        out = pd.DataFrame({
            "snapshot_date": self.snapshot_date,
            "user_id": np.array(self.users, dtype=object)[rows_u[valid]],
            "merchant_id": np.array(self.items, dtype=object)[cols[valid]],
            "cf_score": S[rows_u[valid], cols[valid]],
            "cf_rank": np.tile(np.arange(1, n + 1), len(self.users))[valid],
        })
        return out[OUTPUT_COLUMNS]

    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame:
        """Eval contract (models/base.py): exactly k candidates per user; unknown users share one cold list."""
        cold = _rank_order(self._cold_list_scores()[None], self._cold_items, None)[0][:k]
        cold_scores = self._cold_list_scores()[cold]
        rows = []
        known_order = _rank_order(self._scores, self._cold_items, self._known if self.exclude_known else None)
        for u in user_ids:
            i = self._uidx.get(u)
            if i is None:
                rows += [(u, self.items[j], r, s) for r, (j, s) in enumerate(zip(cold, cold_scores), start=1)]
            else:
                top = known_order[i][:k]
                rows += [(u, self.items[j], r, self._scores[i, j]) for r, j in enumerate(top, start=1)]
        return pd.DataFrame(rows, columns=["user_id", "merchant_id", "rank", "score"])


def _rank_normalise(S: np.ndarray) -> np.ndarray:
    """Per-row rank transform to [0, 1] (scale-free, so the CF and prior terms are comparable)."""
    ranks = S.argsort(axis=1, kind="stable").argsort(axis=1, kind="stable").astype(float)
    return ranks / max(S.shape[1] - 1, 1)


def _rank_order(S: np.ndarray, cold_items: np.ndarray, exclude: np.ndarray | None) -> np.ndarray:
    """Column order per row: score desc, ties by merchant id asc (columns are sorted ids).
    Cold merchants (no history) rank after all scored merchants; excluded cells are dropped (-1 padding)."""
    n_rows, n_cols = S.shape
    col = np.tile(np.arange(n_cols), (n_rows, 1))
    cold = np.tile(cold_items, (n_rows, 1))
    order = np.lexsort((col, -S, cold), axis=1)
    if exclude is None:
        return order
    keep = ~np.take_along_axis(exclude, order, axis=1)
    out = np.full_like(order, -1)
    for r in range(n_rows):
        kept = order[r][keep[r]]
        out[r, : len(kept)] = kept
    return out
