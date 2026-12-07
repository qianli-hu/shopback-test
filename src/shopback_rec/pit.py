"""Future-perturbation test (spec §9.4): the strongest single PIT check.

Delete, scramble or flood every event at/after the cutoff, then re-run the model from scratch through the
SAME code path as the runner (`runner.fit_and_recommend`). The roster lists and the cold list must be
bit-identical. Catches snapshot bugs, side channels to raw data and cross-run caches. It cannot catch leaks
through external tables; `data.load_external` refuses those.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.data import LeakageError, RawData
from shopback_rec.runner import fit_and_recommend
from shopback_rec.snapshot import build_snapshot


def _make(make_model: Callable, raw: RawData, factory_takes_raw: bool):
    # Default = exactly how runner.run builds models (zero-arg). factory_takes_raw=True is only for the
    # leak fixture that simulates a model with a side channel to raw data.
    return make_model(raw) if factory_takes_raw else make_model()


def recommend_at(make_model: Callable, raw: RawData, cutoff, k: int = config.K_MAX,
                 candidate_rule: str = config.CANDIDATE_RULE, factory_takes_raw: bool = False) -> pd.DataFrame:
    snap, _ = build_snapshot(raw, cutoff, candidate_rule)
    recs, cold = fit_and_recommend(_make(make_model, raw, factory_takes_raw), raw, snap, k)
    out = pd.concat([recs, cold.assign(user_id=config.COLD_USER)], ignore_index=True)
    return out[["user_id", "merchant_id", "rank"]].sort_values(["user_id", "rank"]).reset_index(drop=True)


def future_variants(raw: RawData, cutoff, seed: int = 0) -> dict[str, RawData]:
    """Copies of `raw` whose events at/after `cutoff` are deleted, scrambled, or flooded onto one merchant."""
    ev = raw.interactions
    future = (ev["event_timestamp"] >= pd.Timestamp(cutoff)).to_numpy()   # PIT CRITICAL: what models must not see
    rng = np.random.default_rng(seed)
    scrambled = ev.copy()
    for col in ("user_id", "merchant_id"):
        scrambled.loc[future, col] = rng.permutation(scrambled.loc[future, col].to_numpy())
    flooded = pd.concat([ev, ev[future].assign(merchant_id=ev["merchant_id"].iloc[0])], ignore_index=True)
    return {"deleted": replace(raw, interactions=ev[~future].reset_index(drop=True)),
            "scrambled": replace(raw, interactions=scrambled),
            "flooded": replace(raw, interactions=flooded)}


def assert_future_invariant(make_model: Callable, raw: RawData, cutoff, k: int = config.K_MAX, seed: int = 0,
                            candidate_rule: str = config.CANDIDATE_RULE, factory_takes_raw: bool = False) -> None:
    run = lambda r: recommend_at(make_model, r, cutoff, k, candidate_rule, factory_takes_raw)
    base = run(raw)
    variants = {**future_variants(raw, cutoff, seed), "original-rerun": raw}   # rerun catches state kept across runs
    for name, variant in variants.items():
        got = run(variant)
        if not got.equals(base):
            raise LeakageError(f"recommendations changed when events >= {pd.Timestamp(cutoff).date()} were "
                               f"{name}: the model reads post-cutoff information")
