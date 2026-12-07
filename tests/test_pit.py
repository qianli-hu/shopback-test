"""Future-perturbation test + synthetic leak fixture (replaces the affinity canary, Codex C-3b)."""
import re
from pathlib import Path

import pandas as pd
import pytest

from conftest import C
from shopback_rec.data import LeakageError
from shopback_rec.pit import assert_future_invariant
from shopback_rec.sanity import RandomRecommender


class _HistoryPopularity:
    """Well-behaved fixture: global popularity from snap.history only."""
    name = "fixture-pop"

    def fit(self, snap):
        counts = snap.history["merchant_id"].value_counts()
        self._ranked = sorted(snap.candidate_ids, key=lambda m: (-counts.get(m, 0), m))

    def recommend(self, user_ids, k):
        return pd.DataFrame([(u, m, r) for u in user_ids for r, m in enumerate(self._ranked[:k], 1)],
                            columns=["user_id", "merchant_id", "rank"])


class _LeakyPopularity(_HistoryPopularity):
    """Leak fixture: counts ALL events it was handed, including the future."""
    name = "fixture-leaky"

    def __init__(self, events):
        self._events = events

    def fit(self, snap):
        counts = self._events["merchant_id"].value_counts()
        self._ranked = sorted(snap.candidate_ids, key=lambda m: (-counts.get(m, 0), m))


@pytest.mark.parametrize("factory", [_HistoryPopularity, lambda: RandomRecommender(seed=3)])
def test_well_behaved_models_are_future_invariant(raw, factory):
    assert_future_invariant(factory, raw, C, k=5)


def test_leaky_model_is_caught(raw):
    with pytest.raises(LeakageError, match="post-cutoff"):
        assert_future_invariant(lambda r: _LeakyPopularity(r.interactions), raw, C, k=5, factory_takes_raw=True)


def test_models_never_load_data_themselves():
    """Static guard (AGENTS.md #2): model code may not call loaders or read files."""
    models_dir = Path(__file__).resolve().parents[1] / "src" / "shopback_rec" / "models"
    banned = re.compile(r"load_all|_read_|load_external|read_csv|read_parquet|open\(")
    offenders = [p.name for p in models_dir.glob("*.py") if banned.search(p.read_text())]
    assert not offenders, offenders
