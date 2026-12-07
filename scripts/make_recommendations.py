"""Produce the top-5 merchant list per user with the baseline model.

    uv run python scripts/make_recommendations.py [CUTOFF]      # default 2026-03-01 (latest train-period cutoff)

Uses only events before CUTOFF (train access, D11). Writes reports/recommendations_<CUTOFF>.csv:
snapshot_date, user_id, rank, merchant_id, source.
"""
import sys

from shopback_rec import config
from shopback_rec.data import REPO_ROOT, load_all
from shopback_rec.models.baseline import baseline_model
from shopback_rec.snapshot import build_snapshot

cutoff = sys.argv[1] if len(sys.argv) > 1 else str(config.TRAIN_CUTOFFS[-1].date())
snap, _ = build_snapshot(load_all(), cutoff)
recs = baseline_model().fit(snap).recommend(list(snap.users), config.HEADLINE_K)
out = recs.assign(snapshot_date=snap.cutoff.date())[["snapshot_date", "user_id", "rank", "merchant_id", "source"]]
path = REPO_ROOT / "reports" / f"recommendations_{cutoff}.csv"
out.to_csv(path, index=False)
assert (out.groupby("user_id")["merchant_id"].nunique() == config.HEADLINE_K).all()
print(f"{out.user_id.nunique():,} users x {config.HEADLINE_K} merchants -> {path.relative_to(REPO_ROOT)}")
print(out.head(5).to_string(index=False))
