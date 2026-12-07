"""Throwaway prototypes used to choose the baseline order (P17). TRAIN FOLDS ONLY (labels < 2026-04-01). Not production models."""
import time, numpy as np, pandas as pd
from shopback_rec import config
from shopback_rec.data import load_all
from shopback_rec.snapshot import build_snapshot
from shopback_rec.evaluate import evaluate, paired_compare

raw = load_all()                      # train access
assert raw.interactions.event_timestamp.max() < config.VAL_CUTOFF

def topk(S, users, cands, k=10):
    # S: users x cands scores; tie-break merchant_id asc (cands sorted)
    order = np.lexsort((np.tile(np.arange(len(cands)), (len(users),1)), -S), axis=1)[:, :k]
    rows = [(u, cands[j], r+1) for i,u in enumerate(users) for r,j in enumerate(order[i])]
    return pd.DataFrame(rows, columns=["user_id","merchant_id","rank"])

def mats(snap, window_days=None):
    h = snap.history
    if window_days: h = h[h.event_timestamp >= snap.cutoff - pd.Timedelta(days=window_days)]
    users = list(snap.users); cands = list(snap.candidate_ids)
    ui = {u:i for i,u in enumerate(users)}; mi = {m:j for j,m in enumerate(cands)}
    X = np.zeros((len(users), len(cands)))
    hh = h[h.merchant_id.isin(mi)]
    np.add.at(X, (hh.user_id.map(ui).values, hh.merchant_id.map(mi).values), 1.0)
    return users, cands, X

def pop(snap, w=None):
    users, cands, X = mats(snap, w); p = X.sum(0); p = p/ (p.max() or 1)
    return users, cands, np.tile(p, (len(users),1))

def repeat(snap):
    users, cands, X = mats(snap); _,_,P = pop(snap, 90)
    return users, cands, X + 1e-3*P            # own frequency, popularity only breaks ties/fills

def cbf(snap):
    users, cands, X = mats(snap); _,_,P = pop(snap, 90)
    cat = snap.candidates.set_index("merchant_id").loc[cands, "category"].values
    cats = sorted(set(cat)); C = np.array([[c==k for k in cats] for c in cat], float)   # cands x cats
    prof = X @ C; prof = prof / np.maximum(prof.sum(1, keepdims=True), 1)                # user category share
    return users, cands, (prof @ C.T) * (0.5 + 0.5*P) + 1e-3*P

def itemknn(snap):
    users, cands, X = mats(snap); _,_,P = pop(snap, 90)
    B = (X>0).astype(float); n = np.sqrt(B.sum(0)); n[n==0]=1
    Sim = (B.T @ B) / np.outer(n,n); np.fill_diagonal(Sim, 0)
    return users, cands, B @ Sim + 1e-3*P

if __name__ == "__main__":
    MODELS = {"pop_all": lambda s: pop(s), "pop_90d": lambda s: pop(s, 90), "pop_30d": lambda s: pop(s, 30),
              "repeat(own freq)": repeat, "cbf(category)": cbf, "cf(item-kNN)": itemknn}
    rows = []
    for C in config.TRAIN_CUTOFFS:
        snap, truth = build_snapshot(raw, C)
        reps = {}
        for name, f in MODELS.items():
            t=time.time(); users,cands,S = f(snap); recs = topk(S, users, cands); dt=time.time()-t
            rep = evaluate(recs, snap, truth, n_boot=200); reps[name]=rep
            sl = rep.slices.query("relevance=='any' and dimension=='positive_type'").set_index("segment")["mean"]
            rows.append({"cutoff": str(C.date()), "model": name,
                         "recall@5 any": rep.headline("any")["mean"], "recall@5 order": rep.headline("order")["mean"],
                         "ndcg@5 any": rep.headline("any","ndcg")["mean"],
                         "repeat_recall": sl["repeat"], "discovery_recall": sl["discovery"],
                         "coverage": rep.diagnostics["coverage@5"], "secs": round(dt,2)})
        if C == config.TRAIN_CUTOFFS[-1]:
            for name in MODELS:
                if name!="pop_90d": print("paired vs pop_90d (Mar):", name, {k:round(v,4) if isinstance(v,float) else v for k,v in paired_compare(reps[name], reps["pop_90d"]).items() if k in ("delta","ci_lo","ci_hi")})
    df = pd.DataFrame(rows)
    pd.set_option("display.width",200)
    print(df.round(3).to_string(index=False))
    print("\nmean over 3 train folds:\n", df.groupby("model").mean(numeric_only=True).round(3).sort_values("recall@5 any", ascending=False).to_string())
