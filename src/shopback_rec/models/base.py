"""Model contracts. Models see a Snapshot (and, if supervised, past folds). Never Truth, never raw data.

DECISION D13: one time rule for all models. Rule-based models only compute statistics from
`snap.history`. Supervised models also get `folds` built at their own origins with label end <= cutoff.
"""
from __future__ import annotations

from typing import Protocol, Sequence

import pandas as pd

from shopback_rec.snapshot import Snapshot, Truth


class Recommender(Protocol):
    """Rule-based / unsupervised: popularity, repeat, CBF, CF, RRF."""
    name: str

    def fit(self, snap: Snapshot) -> None: ...

    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame:
        """Exactly k unique candidate merchants per user: columns user_id, merchant_id, rank[, score].
        Users not in snap.users (unknown at the cutoff) must all receive the same cold-policy list."""
        ...


class SupervisedRecommender(Protocol):
    """Label-trained models (tree ranker). `folds` come from snapshot.build_training_folds (D13, D15)."""
    name: str
    supervised: bool  # True

    def fit(self, snap: Snapshot, folds: list[tuple[Snapshot, Truth]]) -> None: ...

    def recommend(self, user_ids: Sequence[str], k: int) -> pd.DataFrame: ...
