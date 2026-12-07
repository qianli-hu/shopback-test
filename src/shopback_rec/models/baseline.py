"""Baseline recommender: the user's top repeat merchants + new merchants from item-kNN (P25, D22).

List for a roster user (top-5 with the defaults = 3 repeat + 2 new):
  1. REPEAT slots  - up to `n_repeat` merchants the user already used, by own event count
                     (ties: more popular first, then merchant id).
  2. NEW slots     - merchants the user has never used, by item-kNN score
                     (ties: more popular first, then merchant id). Fills every remaining slot,
                     so a user with fewer than `n_repeat` known merchants simply gets more new ones.
  3. (only if the catalog runs out) the user's remaining known merchants, by count.
A user unknown at the cutoff gets the popularity list (zero-shot, D17).

Exploration slot (D25, `explore_new_merchants=True`): so that brand-new merchants do not go completely
dark, ACTIVE users get ONE new merchant at rank 5: the merchant with no history that launches first on or
after the cutoff. It replaces the weakest new-merchant slot. `baseline_model()` builds the agreed baseline.

Why this model: docs/design/baseline_selection.md. Rule-based class (D13): fit() only computes
statistics from `snap.history`; there are no learned parameters and no labels.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.models.components import interaction_counts, itemknn_scores, popularity
from shopback_rec.snapshot import Snapshot

NEW_SOURCES = ("knn", "popularity")


class RepeatKnnBaseline:
    def __init__(self, n_repeat: int = 3, new_source: str = "knn", pop_window_days: int | None = 90,
                 explore_new_merchants: bool = False):
        if not isinstance(n_repeat, int) or n_repeat < 0:
            raise ValueError("n_repeat must be a non-negative integer")
        if new_source not in NEW_SOURCES:
            raise ValueError(f"new_source must be one of {NEW_SOURCES}")
        self.n_repeat, self.new_source, self.pop_window_days = n_repeat, new_source, pop_window_days
        self.explore_new_merchants = explore_new_merchants          # DECISION D25
        self.name = f"repeat{n_repeat}+{new_source}-new" + ("+explore" if explore_new_merchants else "")

    # ---- fit: statistics from the Snapshot only ------------------------------------------------
    def fit(self, snap: Snapshot) -> "RepeatKnnBaseline":
        self.snapshot_date = snap.cutoff
        self.users, self.items, X = interaction_counts(snap)          # PIT CRITICAL: built from snap.history
        self._uidx = {u: i for i, u in enumerate(self.users)}
        pop = popularity(snap, self.pop_window_days)
        new_score = itemknn_scores(X) if self.new_source == "knn" else np.tile(pop, (len(self.users), 1))

        n_users, n_items = X.shape
        ids = np.tile(np.arange(n_items), (n_users, 1))               # last key: merchant id ascending
        pops = np.tile(pop, (n_users, 1))
        known = X > 0
        # lexsort: last key is primary. Known merchants first by count; unknown merchants first by new_score.
        by_count = np.lexsort((ids, -pops, -X, ~known), axis=1)
        by_new = np.lexsort((ids, -pops, -new_score, known), axis=1)

        self._order = np.empty((n_users, n_items), dtype=int)         # full permutation per user
        self._n_rep = np.minimum(known.sum(axis=1), self.n_repeat)    # repeat slots actually used
        self._n_new = n_items - known.sum(axis=1)
        for u in range(n_users):
            r, n = self._n_rep[u], self._n_new[u]
            rest_known = by_count[u, r:known[u].sum()]
            self._order[u] = np.concatenate([by_count[u, :r], by_new[u, :n], rest_known])
        self._X, self._new_score = X, new_score
        self._cold_order = np.lexsort((np.arange(n_items), -pop))     # popularity, then merchant id
        self._pop = pop
        self._explore_item, self._explore_users = self._exploration(snap) if self.explore_new_merchants else (None, set())
        return self

    def _exploration(self, snap: Snapshot) -> tuple[int | None, set[str]]:
        """D25. New merchant = a candidate with no history that launches on or after the cutoff; pick the one
        launching first (ties: merchant id). Eligible users = active in the days just before the cutoff."""
        cand, h = snap.candidates, snap.history
        new = cand[(cand["launch_date"] >= snap.cutoff) & ~cand["merchant_id"].isin(set(h["merchant_id"]))]
        if new.empty:
            return None, set()
        pick = new.sort_values(["launch_date", "merchant_id"])["merchant_id"].iloc[0]
        # PIT CRITICAL: activity window = [cutoff - 30d, cutoff); history is already < cutoff
        recent = h[h["event_timestamp"] >= snap.cutoff - pd.Timedelta(days=config.EXPLORE_ACTIVE_WINDOW_DAYS)]
        n = recent.groupby("user_id").size()
        return self.items.index(pick), set(n[n >= config.EXPLORE_MIN_EVENTS].index)

    # ---- output --------------------------------------------------------------------------------
    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame:
        """Exactly k merchants per user: user_id, merchant_id, rank, source, component_score.

        source = repeat | new | explore | repeat_overflow | cold. component_score is the score that ordered
        the merchant inside its own section (own count / kNN or popularity score / popularity for cold users;
        0 for the exploration slot, which is chosen by launch date, not by a score).
        """
        if k > len(self.items):
            raise ValueError(f"k={k} exceeds the {len(self.items)} candidate merchants")
        rows = []
        for u in user_ids:
            i = self._uidx.get(u)
            if i is None:                                              # unknown at the cutoff: one shared list
                for r, j in enumerate(self._cold_order[:k], start=1):
                    rows.append((u, self.items[j], r, "cold", self._pop[j]))
                continue
            n_rep, n_new = self._n_rep[i], self._n_new[i]
            entries = []
            for pos, j in enumerate(self._order[i]):
                if pos < n_rep:
                    entries.append((j, "repeat", self._X[i, j]))
                elif pos < n_rep + n_new:
                    entries.append((j, "new", self._new_score[i, j]))
                else:
                    entries.append((j, "repeat_overflow", self._X[i, j]))
                if len(entries) > k:
                    break
            if self._explore_item is not None and u in self._explore_users and k >= config.EXPLORE_RANK:
                entries = [e for e in entries if e[0] != self._explore_item]
                entries.insert(config.EXPLORE_RANK - 1, (self._explore_item, "explore", 0.0))
            for r, (j, source, score) in enumerate(entries[:k], start=1):
                rows.append((u, self.items[j], r, source, score))
        return pd.DataFrame(rows, columns=["user_id", "merchant_id", "rank", "source", "component_score"])


def baseline_model() -> RepeatKnnBaseline:
    """The agreed baseline (D22, D23, D25): repeat top-3 + item-kNN new merchants + exploration slot."""
    return RepeatKnnBaseline(n_repeat=3, new_source="knn", explore_new_merchants=True)


class PopularityRecommender:
    """Reference model: the same most-popular merchants for every user (the brief's point of comparison)."""

    name = "popularity"

    def __init__(self, pop_window_days: int | None = 90):
        self.pop_window_days = pop_window_days

    def fit(self, snap: Snapshot) -> "PopularityRecommender":
        self.items = list(snap.candidate_ids)
        self._pop = popularity(snap, self.pop_window_days)            # PIT CRITICAL: from snap.history only
        self._order = np.lexsort((np.arange(len(self.items)), -self._pop))
        return self

    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame:
        top = self._order[:k]
        rows = [(u, self.items[j], r, "popular", self._pop[j]) for u in user_ids for r, j in enumerate(top, start=1)]
        return pd.DataFrame(rows, columns=["user_id", "merchant_id", "rank", "source", "component_score"])
