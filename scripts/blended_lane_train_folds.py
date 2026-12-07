"""P23: repeat windows + proposed blended (value-weighted) eval lane on TRAIN folds only. Exploratory."""
import sys; sys.path.insert(0,"scripts")
import numpy as np, pandas as pd
from explore_baselines_train_folds import raw, mats, pop, repeat, itemknn, cbf, topk
from shopback_rec import config
from shopback_rec.snapshot import build_snapshot
from shopback_rec.segments import positive_flags
from shopback_rec.models.als import ImplicitALSRetriever

def repeat_window(snap, days):
    users,cands,X = mats(snap, days); _,_,P = pop(snap,90); return users,cands, X + 1e-3*P
def repeat_decay(snap, half_life=30):
    users=list(snap.users); cands=list(snap.candidate_ids); ui={u:i for i,u in enumerate(users)}; mi={m:j for j,m in enumerate(cands)}
    h=snap.history[snap.history.merchant_id.isin(mi)]; age=(snap.cutoff-h.event_timestamp).dt.total_seconds()/86400
    X=np.zeros((len(users),len(cands))); np.add.at(X,(h.user_id.map(ui).values,h.merchant_id.map(mi).values),0.5**(age.values/half_life))
    _,_,P=pop(snap,90); return users,cands,X+1e-3*P
def als(snap):
    m=ImplicitALSRetriever().fit(snap); return m.users,m.items,m._scores
def mix(snap):   # ILLUSTRATIVE ONLY: repeat top-3 + item-kNN top-2 new merchants
    users,cands,R = repeat(snap); _,_,K = itemknn(snap); _,_,X = mats(snap)
    Kd = np.where(X>0,-np.inf,K)
    r_order = topk(R,users,cands,3); k_order = topk(Kd,users,cands,5)
    rows=[]
    for u,g in r_order.groupby("user_id"):
        own=list(g.merchant_id); new=[m for m in k_order[k_order.user_id==u].merchant_id if m not in own][:5-len(own)]
        rows+= [(u,m,r) for r,m in enumerate(own+new,1)]
    return pd.DataFrame(rows,columns=["user_id","merchant_id","rank"])

M = {"popularity":lambda s:pop(s,90),"repeat_all":repeat,"cf_itemknn":itemknn,"cf_als_draft":als}
W=(1,1.5,2,3,5); rows=[]
for C in config.TRAIN_CUTOFFS:
    snap,truth=build_snapshot(raw,C); pos=positive_flags(snap,truth); roster=set(snap.users)
    pos=pos[pos.user_id.isin(roster)&((pos.n_clicks+pos.n_orders)>0)]
    byu={u:g for u,g in pos.groupby("user_id")}
    for name,f in list(M.items())+[("ILLUSTRATIVE mix: repeat3+knn2",None)]:
        if f is None: recs=mix(snap)
        else:
            users,cands,S=f(snap); recs=topk(S,users,cands,5)
        L=recs.groupby("user_id").merchant_id.agg(list).to_dict()
        for w in W:
            vals=[]; seen_r=[]; unseen_r=[]
            for u,g in byu.items():
                gain=dict(zip(g.merchant_id, np.where(g.is_repeat,1.0,w)))
                got=sum(gain.get(m,0) for m in L[u][:5]); ideal=sum(sorted(gain.values(),reverse=True)[:5])
                vals.append((got/ideal, got))
            a=np.array(vals); rows.append(dict(cutoff=str(C.date()),method=name,w=w,nG5=a[:,0].mean(),G5=a[:,1].mean()))
d=pd.DataFrame(rows); df=d.groupby(["method","w"]).G5.mean().unstack().round(3)
pd.set_option("display.width",200); print("UN-normalised value G@5 = sum of gains of hits per user (seen=1, unseen=w), mean of 3 train folds"); print(df.to_string())
