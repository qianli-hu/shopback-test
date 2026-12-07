"""Full re-evaluation of candidate baselines on the TRAIN folds only (P21, P24; D11, D19, D21).

Gate (D21): blended value@5 at w = 3 (seen hit = 1, new-to-user hit = 3), relevance = any interaction.
Monitors: overall recall/NDCG/MRR (+ order), seen/unseen recall, discovery track, coverage, value at w in {1,2,5}.
Folds: cutoffs 2026-01/02/03-01, labels < 2026-04-01. No val/test. Writes reports/baseline_comparison_train_folds.md.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from explore_baselines_train_folds import cbf, itemknn, mats, pop, repeat, topk  # noqa: E402

from shopback_rec import config  # noqa: E402
from shopback_rec.data import REPO_ROOT, load_all  # noqa: E402
from shopback_rec.evaluate import evaluate, paired_compare  # noqa: E402
from shopback_rec.metrics import user_metrics  # noqa: E402
from shopback_rec.models.als import ImplicitALSRetriever  # noqa: E402
from shopback_rec.models.baseline import RepeatKnnBaseline  # noqa: E402
from shopback_rec.segments import positive_flags, user_segments  # noqa: E402
from shopback_rec.snapshot import build_snapshot  # noqa: E402

K = config.HEADLINE_K
GATE = f"value_w{config.BLEND_W:g}"


def scored(f):
    def run(snap):
        users, cands, S = f(snap)
        return topk(S, users, cands, config.K_MAX), (users, cands, S)
    return run


def als(snap):
    m = ImplicitALSRetriever().fit(snap)
    return m.users, m.items, m._scores


def src(**kw):
    """The shipped model class (src/shopback_rec/models/baseline.py) in a given configuration."""
    def run(snap):
        m = RepeatKnnBaseline(**kw).fit(snap)
        return m.recommend(list(snap.users), config.K_MAX)[["user_id", "merchant_id", "rank"]], None
    return run


METHODS = {
    "BASELINE repeat3 + knn-new2": src(n_repeat=3),
    "repeat (all-time, pop fill)": src(n_repeat=5, new_source="popularity"),
    "popularity": scored(lambda s: pop(s, 90)),
    "cbf_category": scored(cbf),
    "cf_itemknn": scored(itemknn),
    "cf_als_draft": scored(als),
    "kNN-new only (repeat0; = baseline's discovery track)": src(n_repeat=0),
    "repeat5 + knn fill": src(n_repeat=5),
    "repeat4 + knn-new1": src(n_repeat=4),
    "repeat2 + knn-new3": src(n_repeat=2),
    "repeat1 + knn-new4": src(n_repeat=1),
    "repeat4 + popular-new1": src(n_repeat=4, new_source="popularity"),
    "repeat3 + popular-new2": src(n_repeat=3, new_source="popularity"),
}

raw = load_all()                                             # train access only
assert raw.interactions["event_timestamp"].max() < config.VAL_CUTOFF

rows, strat_rows, paired_rows, count_rows = [], [], [], []
for C in config.TRAIN_CUTOFFS:
    snap, truth = build_snapshot(raw, C)
    seg, pos, roster = user_segments(snap), positive_flags(snap, truth), set(snap.users)
    unseen = (pos[(pos["n_clicks"] + pos["n_orders"] > 0) & ~pos["is_repeat"] & pos["user_id"].isin(roster)]
              .groupby("user_id")["merchant_id"].agg(set))
    reports = {}
    count_rows.append({"cutoff": C.date(), "users known at cutoff": len(roster),
                       "new arrivals (not in headline)": len(truth.new_arrivals)})
    for name, f in METHODS.items():
        recs, raw_scores = f(snap)
        rep = evaluate(recs, snap, truth, n_boot=200)
        reports[name] = rep
        sl = rep.slices.query("dimension == 'positive_type' and relevance == 'any'").set_index("segment")["mean"]
        h = lambda metric, rel="any": rep.headline(rel, metric)["mean"]
        disc = np.nan
        if raw_scores is not None:                           # discovery track: known merchants excluded
            users, cands, S = raw_scores
            _, _, X = mats(snap)
            L = topk(np.where(X > 0, -np.inf, S), users, cands, K).groupby("user_id")["merchant_id"].agg(list).to_dict()
            disc = float(np.mean([user_metrics(L[u], r, K)["recall"] for u, r in unseen.items()]))
        rows.append({"cutoff": C.date(), "method": name, "GATE value@5 w=3": h(GATE),
                     "value w=1": h("value_w1"), "value w=2": h("value_w2"), "value w=5": h("value_w5"),
                     "recall@5 any": h("recall"), "recall@5 order": h("recall", "order"), "ndcg@5": h("ndcg"),
                     "seen recall": sl["repeat"], "unseen recall": sl["discovery"], "discovery track": disc,
                     "coverage@5": rep.diagnostics["coverage@5"]})
        for dim in ("activity", "value"):
            g = rep.slices.query("dimension == @dim and relevance == 'any' and metric == @GATE")
            for _, r in g.iterrows():
                strat_rows.append({"cutoff": C.date(), "method": name, "dimension": dim,
                                   "segment": r["segment"], "gate": r["mean"], "n": r["n_users"]})
    for name in METHODS:
        if name != "repeat (all-time, pop fill)":
            pc = paired_compare(reports[name], reports["repeat (all-time, pop fill)"], metric=GATE)
            paired_rows.append({"cutoff": str(C.date()), "method": name,
                                "cell": f"{pc['delta']:+.3f} [{pc['ci_lo']:+.3f}, {pc['ci_hi']:+.3f}]"})
    r0 = reports["repeat (all-time, pop fill)"].diagnostics
    count_rows[-1].update({"evaluable (any)": r0["any:n_evaluable"], "not active (excluded)": r0["any:n_not_evaluable"],
                           "evaluable (order)": r0["order:n_evaluable"],
                           "positives on merchants not in candidates": r0["any:n_unreachable_positives"]})

df = pd.DataFrame(rows)
cols = [c for c in df.columns if c not in ("cutoff", "method")]
g = df.groupby("method", sort=False)[cols]
summary = g.mean().round(3).astype(str) + " (" + g.min().round(3).astype(str) + "–" + g.max().round(3).astype(str) + ")"
summary = summary.loc[df.groupby("method", sort=False)["GATE value@5 w=3"].mean().sort_values(ascending=False).index]
paired = pd.DataFrame(paired_rows).pivot(index="method", columns="cutoff", values="cell")
counts = pd.DataFrame(count_rows).set_index("cutoff")
strat = (pd.DataFrame(strat_rows).groupby(["dimension", "segment", "method"], sort=False)["gate"].mean()
         .unstack("method").round(3))

out = REPO_ROOT / "reports" / "baseline_comparison_train_folds.md"
out.write_text(
    "# Baseline re-evaluation under the full framework: train folds only\n\n"
    "_Generated by `scripts/baseline_comparison_train_folds.py`. Cells: mean over the 3 train folds (min–max). "
    "Cutoffs 2026-01/02/03-01; labels < 2026-04-01. Why the baseline was chosen: `docs/design/baseline_selection.md`. **Gate** = blended value@5 at w = 3 (D21); everything else is a monitor._\n\n"
    "## Gate + monitors\n\n"
    "`unseen recall` = recall on new-to-user positives **within the model's own mixed list**. `discovery track` (D19) = the same "
    "recall when known merchants are removed from the list first; it is shown for single-score prototypes, and for the shipped "
    "baseline it is the `kNN-new only` row. Prototype rows (popularity, cbf, cf_itemknn, cf_als_draft) come from "
    "`scripts/explore_baselines_train_folds.py` and add a small popularity term to break ties; the other rows are the shipped class.\n\n"
    + summary.to_markdown() +
    "\n\n## Paired gate delta vs repeat-only, per fold (delta [95% bootstrap CI over that fold's users])\n\n"
    "Each interval belongs to one fold. They are not pooled: a mean of interval endpoints is not a confidence interval.\n\n"
    + paired.to_markdown() +
    "\n\n## Who is evaluated (per fold)\n\n" + counts.to_markdown() +
    "\n\nNo candidate merchant lacks history in these folds, so they give **no evidence on cold-start merchants**.\n" +
    "\n\n## Gate by segment (mean over folds)\n\n" + strat.to_markdown() + "\n")
pd.set_option("display.width", 250)
print(paired.to_string()); print(counts.to_string())
