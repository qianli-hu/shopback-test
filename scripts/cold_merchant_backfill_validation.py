"""EXPERIMENT (P31): backfill merchants with no history using attribute/embedding neighbours. Validation month.

"yes this will be out of fold but let us try it": the train period has no merchant launches, so this can
only be tried on validation (cutoff 2026-04-01). It is therefore designed AND judged on the same month:
exploratory evidence, not a confirmed result. Runs go through the logged runner (D11).

Idea: a merchant m with no history at the cutoff borrows signal from its N most similar merchants that do
have history:   score(u, m) = mean over neighbours j of affinity(u, j),
                affinity(u, j) = 1[u used j] + item-kNN score(u, j)
Similarity variants:  bge (cosine of BGE-small embeddings of "category + cashback + launch year"),
                      attrs (same category, nearest cashback rate),  category (all merchants of the category).
Placement policies:   compete (cold merchants enter the baseline's new-merchant slots by score),
                      reserve (the best cold merchant takes slot 5).
Control:              reserve-popular (same cold merchant for everyone: the one whose neighbours are most popular).
N = 10 neighbours, fixed. Nothing else is tuned. Writes reports/cold_merchant_backfill_validation.md.
"""
import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.data import REPO_ROOT
from shopback_rec.evaluate import GATE_METRIC, paired_compare
from shopback_rec.models.baseline import RepeatKnnBaseline
from shopback_rec.models.components import interaction_counts, itemknn_scores, popularity
from shopback_rec.runner import run

N_NEIGHBOURS = 10
RESERVED_RANK = 5
_emb = np.load(REPO_ROOT / "data/processed/merchant_bge_small.npz", allow_pickle=True)
BGE = dict(zip(_emb["ids"], _emb["E"]))


class BackfillBaseline:
    def __init__(self, similarity: str, policy: str):
        self.similarity, self.policy = similarity, policy

    def fit(self, snap):
        self.base = RepeatKnnBaseline(n_repeat=3).fit(snap)
        users, items, X = interaction_counts(snap)
        self.users, self.items, self._u = users, items, {u: i for i, u in enumerate(users)}
        has_hist = X.sum(axis=0) > 0
        self.cold = np.flatnonzero(~has_hist)
        warm = np.flatnonzero(has_hist)
        affinity = (X > 0).astype(float) + itemknn_scores(X)          # users x items
        cand = snap.candidates.set_index("merchant_id").loc[items]
        cat, rate = cand["category"].to_numpy(), cand["base_cashback_rate"].to_numpy()
        pop = popularity(snap, 90)
        self.cold_score = np.zeros((len(users), len(self.cold)))
        self.cold_prior = np.zeros(len(self.cold))
        for c, m in enumerate(self.cold):
            if self.similarity == "bge":
                sim = np.array([BGE[items[j]] @ BGE[items[m]] for j in warm])
                nb = warm[np.argsort(-sim, kind="stable")[:N_NEIGHBOURS]]
            elif self.similarity == "attrs":
                same = warm[cat[warm] == cat[m]]
                nb = same[np.argsort(np.abs(rate[same] - rate[m]), kind="stable")[:N_NEIGHBOURS]]
            else:                                                    # category
                nb = warm[cat[warm] == cat[m]]
            self.cold_score[:, c] = affinity[:, nb].mean(axis=1)
            self.cold_prior[c] = pop[nb].mean()
        return self

    def recommend(self, user_ids, k):
        base = self.base.recommend(user_ids, k)
        if len(self.cold) == 0:
            return base[["user_id", "merchant_id", "rank"]]
        rows = []
        for u, g in base.groupby("user_id", sort=False):
            lst, src, sc = list(g["merchant_id"]), list(g["source"]), list(g["component_score"])
            i = self._u.get(u)
            if i is None:                                            # unknown user: unchanged cold list
                rows += [(u, m, r) for r, m in enumerate(lst, 1)]
                continue
            if self.policy == "reserve-popular":
                pick = self.items[self.cold[np.argmax(self.cold_prior)]]
                lst = [m for m in lst if m != pick]
                lst.insert(RESERVED_RANK - 1, pick)
            elif self.policy == "reserve":
                order = np.lexsort((self.cold, -self.cold_score[i]))
                pick = self.items[self.cold[order[0]]]
                lst = [m for m in lst if m != pick]
                lst.insert(RESERVED_RANK - 1, pick)
            else:                                                    # compete inside the new-merchant section
                cold_ids = {self.items[m]: self.cold_score[i, c] for c, m in enumerate(self.cold)}
                keep = [m for m, s in zip(lst, src) if s != "new"]
                pool = {m: s for m, s_, s in zip(lst, src, sc) if s_ == "new" and m not in cold_ids}
                pool.update(cold_ids)
                new = sorted(pool, key=lambda m: (-pool[m], m))
                n_rep = sum(s == "repeat" for s in src)
                lst = keep[:n_rep] + new + keep[n_rep:]
            rows += [(u, m, r) for r, m in enumerate(lst[:k], 1)]
        return pd.DataFrame(rows, columns=["user_id", "merchant_id", "rank"])


VARIANTS = {"BASELINE (no backfill)": lambda: RepeatKnnBaseline(n_repeat=3)}
for sim in ("bge", "attrs", "category"):
    for pol in ("compete", "reserve"):
        VARIANTS[f"{sim} neighbours · {pol}"] = (lambda s=sim, p=pol: BackfillBaseline(s, p))
VARIANTS["control: same popular-looking new merchant for all · reserve"] = lambda: BackfillBaseline("category", "reserve-popular")

reps = {n: run(f, config.VAL_CUTOFF, name=n, params={"experiment": "cold_backfill_P31"}) for n, f in VARIANTS.items()}
base = reps["BASELINE (no backfill)"]
rows = []
for n, r in reps.items():
    s = r.slices[(r.slices["relevance"] == "any") & (r.slices["dimension"] == "positive_type")].set_index("segment")
    cm = s.loc["cold_merchant"]
    g = r.gate()
    pc = None if n.startswith("BASELINE") else paired_compare(r, base, metric=GATE_METRIC)
    po = None if n.startswith("BASELINE") else paired_compare(r, base, relevance="order", metric="recall")
    rows.append({"variant": n, "gate value@5 w=3": f"{g['mean']:.3f} [{g['ci_lo']:.3f}, {g['ci_hi']:.3f}]",
                 "gate vs baseline (paired)": "—" if pc is None else f"{pc['delta']:+.3f} [{pc['ci_lo']:+.3f}, {pc['ci_hi']:+.3f}]",
                 "Recall@5 any": round(r.headline("any")["mean"], 3), "Recall@5 order": round(r.headline("order")["mean"], 3),
                 "order recall vs baseline": "—" if po is None else f"{po['delta']:+.3f} [{po['ci_lo']:+.3f}, {po['ci_hi']:+.3f}]",
                 "recall on no-history merchants": round(cm["mean"], 3),
                 "new-merchant recall (all new-to-user)": round(s.loc["discovery", "mean"], 3),
                 "seen recall": round(s.loc["repeat", "mean"], 3),
                 "share of top-5 slots on no-history merchants": round(r.diagnostics["cold_merchant_slot_share@5"], 3)})
T = pd.DataFrame(rows).set_index("variant")
d = base.diagnostics
cm = base.slices[(base.slices["relevance"] == "any") & (base.slices["segment"] == "cold_merchant")].iloc[0]
ctx = (f"Validation fold (cutoff 2026-04-01): {d['any:n_evaluable']:,} scored users; {d['any:n_positives']:,} positives, "
       f"{int(cm['n_positives'])} of them on merchants with no history at the cutoff ({int(cm['n_users'])} users); "
       f"{d['n_candidates']} candidate merchants.")
(REPO_ROOT / "reports" / "cold_merchant_backfill_validation.md").write_text(
    "# Experiment: backfilling no-history merchants with embedding / attribute neighbours (validation month)\n\n"
    "_Generated by `scripts/cold_merchant_backfill_validation.py`. **Exploratory**: designed and judged on the same month, "
    "because the train period has no merchant launches. 10 neighbours, fixed; nothing tuned._\n\n" + ctx + "\n\n" + T.to_markdown() + "\n")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(ctx); print(T.T.to_string())
