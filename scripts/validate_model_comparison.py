"""Validation-month comparison (P29): baseline vs popularity, content-based, ALS (raw, untuned). Cutoff 2026-04-01.

Two views per model, both through runner.run (the only path to validation data, D11; logged):
  comprehensive - the model's normal top-5 (known merchants allowed); all positives, split seen / new
  discovery     - the same model with known merchants removed from the list; new-to-user positives only
Nothing is tuned: baseline fixed by D22/D23; ALS = draft defaults; CBF = the category prototype.
Writes reports/validation_model_comparison.md.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import explore_baselines_train_folds as proto  # noqa: E402  (prototype scoring functions only)

from shopback_rec import config  # noqa: E402
from shopback_rec.data import REPO_ROOT  # noqa: E402
from shopback_rec.evaluate import GATE_METRIC, NORM_METRIC, paired_compare  # noqa: E402
from shopback_rec.models.als import ImplicitALSRetriever  # noqa: E402
from shopback_rec.models.baseline import PopularityRecommender, RepeatKnnBaseline  # noqa: E402
from shopback_rec.runner import run  # noqa: E402

CUTOFF = config.VAL_CUTOFF


class CategoryCBF:
    """Adapter around the category-profile prototype (scripts/explore_baselines_train_folds.cbf)."""

    def __init__(self, exclude_known: bool = False):
        self.exclude_known = exclude_known

    def fit(self, snap):
        self.users, self.items, S = proto.cbf(snap)
        _, _, X = proto.mats(snap)
        self._S = np.where(X > 0, -np.inf, S) if self.exclude_known else S
        self._cold = proto.pop(snap, 90)[2][0]                      # unknown users: popularity
        self._u = {u: i for i, u in enumerate(self.users)}

    def recommend(self, user_ids, k):
        rows = []
        for u in user_ids:
            s = self._S[self._u[u]] if u in self._u else self._cold
            order = np.lexsort((np.arange(len(s)), -s))[:k]
            rows += [(u, self.items[j], r) for r, j in enumerate(order, start=1)]
        return pd.DataFrame(rows, columns=["user_id", "merchant_id", "rank"])


MODELS = {  # name: (comprehensive factory, discovery factory)
    "BASELINE repeat3 + kNN-new2": (lambda: RepeatKnnBaseline(n_repeat=3), lambda: RepeatKnnBaseline(n_repeat=0)),
    "Popularity": (PopularityRecommender, lambda: RepeatKnnBaseline(n_repeat=0, new_source="popularity")),
    "Content-based (category)": (CategoryCBF, lambda: CategoryCBF(exclude_known=True)),
    "Collaborative ALS (raw, untuned)": (ImplicitALSRetriever, lambda: ImplicitALSRetriever(exclude_known=True)),
    "Repeat only (reference)": (lambda: RepeatKnnBaseline(n_repeat=5, new_source="popularity"), None),
}


def ci(h, signed=False):
    f = "+.3f" if signed else ".3f"
    return f"{h['mean']:{f}} [{h['ci_lo']:{f}}, {h['ci_hi']:{f}}]" if "mean" in h else \
           f"{h['delta']:{f}} [{h['ci_lo']:{f}}, {h['ci_hi']:{f}}]"


def slice_row(rep, rel, segment):
    s = rep.slices
    r = s[(s["relevance"] == rel) & (s["dimension"] == "positive_type") & (s["segment"] == segment)].iloc[0]
    return r


comp, disc = {}, {}
for name, (full, discovery) in MODELS.items():
    comp[name] = run(full, CUTOFF, name=name, params={"view": "comprehensive", "purpose": "P29"})
    if discovery is not None:
        disc[name] = run(discovery, CUTOFF, name=name, params={"view": "discovery", "purpose": "P29"})

base = "BASELINE repeat3 + kNN-new2"
rows_c, rows_k, rows_d, rows_s = [], [], [], []
for name, r in comp.items():
    d = r.diagnostics
    h = lambda metric, rel="any", k=5: r.headline(rel, metric, k)
    rows_c.append({
        "model": name, "GATE value@5 (w=3)": ci(h(GATE_METRIC)),
        "vs baseline (paired)": "—" if name == base else ci(paired_compare(r, comp[base], metric=GATE_METRIC), True),
        "normalised value": round(h(NORM_METRIC)["mean"], 3),
        "value w=1": round(h("value_w1")["mean"], 3), "value w=2": round(h("value_w2")["mean"], 3),
        "value w=5": round(h("value_w5")["mean"], 3),
        "Recall@5 any": ci(h("recall")), "Recall@5 order": ci(h("recall", "order")),
        "Precision@5": round(h("precision")["mean"], 3), "MRR@5": round(h("mrr")["mean"], 3),
        "NDCG@5": round(h("ndcg")["mean"], 3),
        "seen-merchant recall": round(slice_row(r, "any", "repeat")["mean"], 3),
        "new-merchant recall": round(slice_row(r, "any", "discovery")["mean"], 3),
        "recall on merchants with no history": round(slice_row(r, "any", "cold_merchant")["mean"], 3),
        "zero-hit users": round(d["any:zero_hit_share@5"], 3), "repeat share of hits": round(d["any:repeat_hit_share@5"], 3),
        "catalog coverage@5": round(d["coverage@5"], 3), "top-10 merchants' share of slots": round(d["head10_slot_share@5"], 3)})
    rows_k.append({"model": name, **{f"Recall@{k}": round(h("recall", k=k)["mean"], 3) for k in config.KS},
                   **{f"gate@{k}": round(h(GATE_METRIC, k=k)["mean"], 3) for k in config.KS}})
    for dim in ("activity", "value"):
        g = r.slices[(r.slices["relevance"] == "any") & (r.slices["dimension"] == dim) & (r.slices["metric"] == GATE_METRIC)]
        rows_s += [{"model": name, "segment": f"{dim}: {s}", "gate": round(m, 3)} for s, m in zip(g["segment"], g["mean"])]

for name, r in disc.items():
    a, o, cold = slice_row(r, "any", "discovery"), slice_row(r, "order", "discovery"), slice_row(r, "any", "cold_merchant")
    rows_d.append({
        "model": name,
        "new-merchant Recall@5 (any)": f"{a['mean']:.3f} [{a['ci_lo']:.3f}, {a['ci_hi']:.3f}]",
        "new-merchant Recall@5 (order)": f"{o['mean']:.3f} [{o['ci_lo']:.3f}, {o['ci_hi']:.3f}]",
        "users with a new-merchant positive": int(a["n_users"]), "new-merchant positives": int(a["n_positives"]),
        "new-merchant hits per evaluable user": ci(r.headline("any", "value_w1")),
        "vs baseline's discovery list (paired)": "—" if name == base else ci(paired_compare(r, disc[base], metric="value_w1"), True),
        "users with ≥1 new-merchant hit": round(1 - r.diagnostics["any:zero_hit_share@5"], 3),
        "recall on merchants with no history": round(cold["mean"], 3),
        "catalog coverage@5": round(r.diagnostics["coverage@5"], 3)})

d0 = comp[base].diagnostics
cold0 = slice_row(comp[base], "any", "cold_merchant")
ctx = (f"Users known at cutoff {d0['n_roster']:,} · scored (active in April) {d0['any:n_evaluable']:,} · with an order "
       f"{d0['order:n_evaluable']:,} · positives {d0['any:n_positives']:,}, of which new-to-user "
       f"{int(slice_row(comp[base], 'any', 'discovery')['n_positives']):,} and on merchants with no history at the cutoff "
       f"{int(cold0['n_positives']):,} · candidate merchants {d0['n_candidates']} · new arrivals {d0['n_new_arrivals']}.")
C = pd.DataFrame(rows_c).set_index("model").T
Kt = pd.DataFrame(rows_k).set_index("model")
D = pd.DataFrame(rows_d).set_index("model").T
S = pd.DataFrame(rows_s).pivot(index="segment", columns="model", values="gate")[list(comp)]

(REPO_ROOT / "reports" / "validation_model_comparison.md").write_text(
    "# Validation month (April 2026): baseline vs popularity, content-based, ALS\n\n"
    "_Generated by `scripts/validate_model_comparison.py` through the logged runner. Lists built at 2026-04-01 from earlier "
    "events only; judged on April. **No tuning**: baseline fixed (D22/D23); ALS = draft defaults (32 factors, alpha 10, reg 0.1, "
    "15 iterations, popularity blend); content-based = category-profile prototype. Intervals: 95% bootstrap over users._\n\n"
    + ctx + "\n\n## A. Comprehensive view (known + new merchants; the model's normal top-5)\n\n" + C.to_markdown() +
    "\n\n### By list length K\n\n" + Kt.to_markdown() +
    "\n\n### Gate by user segment\n\n" + S.to_markdown() +
    "\n\n## B. Discovery-only view (known merchants removed from each list; new-to-user positives only)\n\n" + D.to_markdown() + "\n")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 40)
print(ctx); print(C.to_string()); print(Kt.to_string()); print(S.to_string()); print(D.to_string())
