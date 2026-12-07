"""OWNER-AUTHORISED validation analysis (P32): what do April's no-history merchants and their users have in common?

"what do they have in common (in the validation month showing up in a user's real GT top-5?) do they have
higher cash backs?"  This reads validation outcomes directly (not through runner.run), on the owner's explicit
instruction; the access is logged in runs/data_access_log.jsonl. Anything designed from this is fitted to April.
"""
import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.data import _HELD_OUT_KEY, load_all
from shopback_rec.segments import user_segments
from shopback_rec.snapshot import build_snapshot

pd.set_option("display.width", 220)
raw = load_all(access="val", unlock=_HELD_OUT_KEY)      # owner-authorised (P32); logged
snap, truth = build_snapshot(raw, config.VAL_CUTOFF)
lab = truth.labels[truth.labels["user_id"].isin(set(snap.users))]
hist_m = set(snap.history["merchant_id"])
cand = snap.candidates.set_index("merchant_id")
cold = cand[~cand.index.isin(hist_m)].copy()
n_users = lab["user_id"].nunique()

g = lab[lab["merchant_id"].isin(cold.index)].groupby("merchant_id").agg(users=("user_id", "nunique"), orders=("n_orders", "sum"),
                                                                    clicks=("n_clicks", "sum"))
cold = cold.join(g).fillna(0)
cold["live_days_in_april"] = (pd.Timestamp("2026-05-01") - cold["launch_date"]).dt.days
cold["users_per_live_day"] = (cold["users"] / cold["live_days_in_april"]).round(2)
cold["share_of_active_users"] = (cold["users"] / n_users).round(4)
print(f"{len(cold)} candidate merchants with no history at 2026-04-01; {n_users} active users")
print(cold.sort_values("users", ascending=False)[["category", "base_cashback_rate", "launch_date", "live_days_in_april",
                                                  "users", "orders", "users_per_live_day", "share_of_active_users"]].to_string())
warm = cand[cand.index.isin(hist_m)]
print("\ncashback: new merchants mean %.4f (median %.4f) vs established %.4f (median %.4f)" % (
    cold.base_cashback_rate.mean(), cold.base_cashback_rate.median(), warm.base_cashback_rate.mean(), warm.base_cashback_rate.median()))
print("Spearman with users reached:  cashback %.2f | live days %.2f | users/live-day vs cashback %.2f" % (
    cold.users.corr(cold.base_cashback_rate, method="spearman"), cold.users.corr(cold.live_days_in_april, method="spearman"),
    cold.users_per_live_day.corr(cold.base_cashback_rate, method="spearman")))
print("by category:\n", cold.groupby("category").agg(n=("users", "size"), users=("users", "sum"), per_merchant=("users", "mean"),
                                                    cashback=("base_cashback_rate", "mean")).round(3).to_string())
# established merchants' per-user reach in April for scale
wl = lab[lab["merchant_id"].isin(warm.index)].groupby("merchant_id")["user_id"].nunique()
print("\nreach (share of active users) - new merchants: median %.4f, max %.4f | established: median %.4f, p90 %.4f" % (
    cold.share_of_active_users.median(), cold.share_of_active_users.max(), (wl / n_users).median(), (wl / n_users).quantile(.9)))

# ---- who engages with new merchants?
seg = user_segments(snap)
hist = snap.history.merge(cand[["category"]], left_on="merchant_id", right_index=True)
u = pd.DataFrame(index=sorted(set(lab["user_id"])))
u["took_new"] = u.index.isin(set(lab[lab["merchant_id"].isin(cold.index)]["user_id"]))
u = u.join(seg[["n_events", "activity", "value"]])
u["known_merchants"] = snap.history.groupby("user_id")["merchant_id"].nunique().reindex(u.index)
u["april_merchants"] = lab.groupby("user_id")["merchant_id"].nunique().reindex(u.index)
r90 = snap.history[snap.history["event_timestamp"] >= snap.cutoff - pd.Timedelta(days=90)]
first = snap.history.groupby(["user_id", "merchant_id"])["event_timestamp"].min().reset_index()
u["new_to_user_merchants_last_90d"] = first[first["event_timestamp"] >= snap.cutoff - pd.Timedelta(days=90)].groupby("user_id").size().reindex(u.index).fillna(0)
u["events_last_30d"] = snap.history[snap.history["event_timestamp"] >= snap.cutoff - pd.Timedelta(days=30)].groupby("user_id").size().reindex(u.index).fillna(0)
print(f"\nusers who engaged with >=1 new merchant in April: {u.took_new.sum()} of {len(u)} ({u.took_new.mean():.1%})")
print(u.groupby("took_new")[["n_events", "known_merchants", "events_last_30d", "new_to_user_merchants_last_90d", "april_merchants"]].mean().round(2).to_string())
for dim in ("activity", "value"):
    print(dim, u.groupby(dim)["took_new"].mean().round(3).to_dict())
for col, bins in (("new_to_user_merchants_last_90d", [-1, 0, 1, 2, 4, 99]), ("events_last_30d", [-1, 0, 2, 5, 99])):
    b = pd.cut(u[col], bins)
    print(col, u.groupby(b, observed=True)["took_new"].agg(["mean", "size"]).round(3).to_dict("index"))

# ---- does the user's category taste predict WHICH new merchant?
shares = hist.groupby(["user_id", "category"]).size().unstack(fill_value=0)
shares = shares.div(shares.sum(axis=1), axis=0)
cp = lab[lab["merchant_id"].isin(cold.index)].merge(cold[["category", "base_cashback_rate"]], left_on="merchant_id", right_index=True)
cp["own_share"] = [shares.at[a, c] if a in shares.index else 0 for a, c in zip(cp["user_id"], cp["category"])]
cp["is_top_cat"] = [shares.loc[a].idxmax() == c if a in shares.index else False for a, c in zip(cp["user_id"], cp["category"])]
exp = (cold["category"].value_counts(normalize=True) * shares.reindex(cp["user_id"].unique()).mean()).sum()
print(f"\nnew-merchant positives: {len(cp)} | in the user's top category {cp.is_top_cat.mean():.3f} | mean own-share of that category "
      f"{cp.own_share.mean():.3f} (expected if unrelated: {exp:.3f})")
print("positives-weighted mean cashback of new merchants taken: %.4f vs unweighted mean of new merchants %.4f" % (
    cp.base_cashback_rate.mean(), cold.base_cashback_rate.mean()))
# ---- ceilings for a reserved slot
print("\nceilings for ONE reserved slot: best single new merchant for everyone reaches %.1f%% of active users; "
      "a perfect per-user pick reaches %.1f%%" % (100 * cold.share_of_active_users.max(), 100 * u.took_new.mean()))
