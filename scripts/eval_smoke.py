"""Smoke run of the eval framework on a TRAIN fold (C = 2026-03-01, labels = March 2026). D11-compliant.

Runs only the sanity bounds (oracle = ceiling, random = floor), NOT a recommender (roadmap step 0).
Usage: uv run python scripts/eval_smoke.py
"""
import pandas as pd

from shopback_rec import config
from shopback_rec.data import load_all
from shopback_rec.evaluate import evaluate, paired_compare
from shopback_rec.pit import assert_future_invariant
from shopback_rec.runner import run
from shopback_rec.sanity import OracleRecommender, RandomRecommender
from shopback_rec.segments import user_segments
from shopback_rec.snapshot import build_snapshot

pd.set_option("display.width", 160)
CUTOFF = config.TRAIN_CUTOFFS[-1]

raw = load_all()                                   # train access: events < 2026-04-01
snap, truth = build_snapshot(raw, CUTOFF)

oracle = OracleRecommender(truth)
oracle.fit(snap)
rep_oracle = evaluate(oracle.recommend(snap.users, config.K_MAX), snap, truth)
rep_random = run(lambda: RandomRecommender(seed=0), CUTOFF, name="random-sanity", params={"seed": 0})

print(f"== fold: cutoff {CUTOFF.date()}  labels [{snap.cutoff.date()}, {snap.horizon_end.date()})")
print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rep_random.diagnostics.items()})
print("\n== random (floor) @5\n", rep_random.table())
print("\n== oracle (ceiling, reads Truth) @5\n", rep_oracle.table())
print("\n== paired: oracle - random, recall@5 (any)\n", paired_compare(rep_oracle, rep_random))
print("\n== segment sizes (roster, PIT thresholds)")
seg = user_segments(snap)
evaluable = set(truth.relevant("any")) & set(snap.users)
for dim in ("activity", "value"):
    print(dim, seg.assign(evaluable=seg.index.isin(evaluable)).groupby(dim)["evaluable"].agg(["size", "sum"])
          .rename(columns={"size": "roster", "sum": "evaluable"}).to_dict("index"))
print("\n== positive-type slices (oracle, any, recall@5)")
print(rep_oracle.slices.query("dimension == 'positive_type' and relevance == 'any'")
      [["segment", "mean", "n_users", "n_positives"]].to_string(index=False))
assert_future_invariant(lambda: RandomRecommender(seed=0), raw, CUTOFF)
print("\n== future-perturbation test (random, real data): PASSED")
