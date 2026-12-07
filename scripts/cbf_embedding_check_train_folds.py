"""P27: does an embedding-based (soft) category similarity help content-based filtering? TRAIN FOLDS ONLY.

Variants (score = pref_u(category of m) x (0.5 + 0.5 pop) + 0.001 pop; order weight 2, click weight 1):
  hard     - pref = user's own category shares (the existing prototype, with order weighting)
  bge      - pref = shares @ S_bge, S_bge = cosine of BGE-small embeddings of the 6 category names (centred, sharpened)
  learned  - pref = shares @ S_data, S_data = cosine between category columns of the user x category matrix (history only)
Needs /tmp scratch file bge_sim.npy (see docs/design/baseline_selection.md "CBF embeddings"); exploratory, not shipped.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from explore_baselines_train_folds import mats, pop, topk  # noqa: E402

from shopback_rec import config  # noqa: E402
from shopback_rec.data import load_all  # noqa: E402
from shopback_rec.evaluate import evaluate  # noqa: E402
from shopback_rec.metrics import user_metrics  # noqa: E402
from shopback_rec.segments import positive_flags  # noqa: E402
from shopback_rec.snapshot import build_snapshot  # noqa: E402

CATS = ["Electronics", "Fashion", "Food", "Health", "Marketplace", "Travel"]
S_BGE = np.load(sys.argv[1])
raw = load_all()
assert raw.interactions["event_timestamp"].max() < config.VAL_CUTOFF


def profile(snap):
    users, cands = list(snap.users), list(snap.candidate_ids)
    ui = {u: i for i, u in enumerate(users)}
    cat = snap.candidates.set_index("merchant_id").loc[cands, "category"].to_numpy()
    C = np.array([[c == k for k in CATS] for c in cat], float)            # merchants x categories
    h = snap.history.merge(snap.candidates[["merchant_id", "category"]], on="merchant_id")
    P = np.zeros((len(users), len(CATS)))
    np.add.at(P, (h["user_id"].map(ui).to_numpy(), h["category"].map(CATS.index).to_numpy()),
              np.where(h["event_type"].eq("order"), 2.0, 1.0))
    return users, cands, C, P / np.maximum(P.sum(1, keepdims=True), 1e-9), P


def sharpen(S):
    off = S[~np.eye(len(S), dtype=bool)]
    Z = np.clip((S - off.min()) / (1 - off.min()), 0, 1)                   # rescale so the weakest pair = 0
    return Z


def variant(kind):
    def f(snap):
        users, cands, C, share, P = profile(snap)
        if kind == "hard":
            pref = share
        elif kind == "bge":
            pref = share @ sharpen(S_BGE)
        else:
            B = P / np.maximum(np.linalg.norm(P, axis=0, keepdims=True), 1e-9)
            pref = share @ sharpen(B.T @ B)
        _, _, popm = pop(snap, 90)
        p = popm[0]
        return users, cands, (pref @ C.T) * (0.5 + 0.5 * p) + 1e-3 * p
    return f


rows = []
for cut in config.TRAIN_CUTOFFS:
    snap, truth = build_snapshot(raw, cut)
    pos = positive_flags(snap, truth)
    unseen = (pos[~pos["is_repeat"] & pos["user_id"].isin(set(snap.users))].groupby("user_id")["merchant_id"].agg(set))
    for name, f in {"popularity": lambda s: pop(s, 90), "cbf hard category": variant("hard"),
                    "cbf BGE soft category": variant("bge"), "cbf data-learned soft category": variant("learned")}.items():
        users, cands, S = f(snap)
        _, _, X = mats(snap)
        rep = evaluate(topk(S, users, cands), snap, truth, n_boot=50)
        L = topk(np.where(X > 0, -np.inf, S), users, cands, 5).groupby("user_id")["merchant_id"].agg(list).to_dict()
        rows.append({"cutoff": str(cut.date()), "method": name, "overall recall@5": rep.headline("any")["mean"],
                     "ndcg@5": rep.headline("any", "ndcg")["mean"],
                     "discovery-track recall@5": np.mean([user_metrics(L[u], r, 5)["recall"] for u, r in unseen.items()])})
df = pd.DataFrame(rows)
g = df.groupby("method", sort=False).mean(numeric_only=True).round(3)
rng = df.groupby("method", sort=False)["discovery-track recall@5"].agg(["min", "max"]).round(3)
g["discovery min–max"] = rng["min"].astype(str) + "–" + rng["max"].astype(str)
print(g.to_string())
# is there any cross-category structure to exploit? share of NEW-merchant positives in the user's top category
snap, truth = build_snapshot(raw, config.TRAIN_CUTOFFS[-1])
users, cands, C, share, P = profile(snap)
pos = positive_flags(snap, truth); new = pos[~pos["is_repeat"] & pos["user_id"].isin(set(users))].merge(snap.candidates[["merchant_id", "category"]], on="merchant_id")
ui = {u: i for i, u in enumerate(users)}
top_cat = np.array(CATS)[share.argmax(1)]
new["in_top_cat"] = [top_cat[ui[u]] == c for u, c in zip(new["user_id"], new["category"])]
new["own_share"] = [share[ui[u], CATS.index(c)] for u, c in zip(new["user_id"], new["category"])]
base = snap.candidates["category"].value_counts(normalize=True)
print(f"\nMarch fold, new-to-user positives: {len(new)} | in user's top category: {new.in_top_cat.mean():.3f} "
      f"| mean own-share of that category: {new.own_share.mean():.3f} | if categories were picked at random by merchant count: {(base**2).sum():.3f}")
