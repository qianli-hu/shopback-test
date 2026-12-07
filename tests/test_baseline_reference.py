"""Independent re-derivation of the baseline lists (P28): plain dictionaries and loops, no shared code
with models/. Compared with the shipped class on real train-period data (D11)."""
import math
from collections import Counter, defaultdict

import pandas as pd

from shopback_rec.data import load_all
from shopback_rec.models.baseline import RepeatKnnBaseline
from shopback_rec.snapshot import build_snapshot


def reference_lists(history: pd.DataFrame, candidates: list[str], cutoff, users, k=5, n_repeat=3):
    cand = set(candidates)
    counts, users_of = defaultdict(Counter), defaultdict(set)
    pop = Counter()
    for u, m, ts in zip(history["user_id"], history["merchant_id"], history["event_timestamp"]):
        if m not in cand:
            continue
        counts[u][m] += 1
        users_of[m].add(u)
        if ts >= cutoff - pd.Timedelta(days=90):
            pop[m] += 1
    out = {}
    for u in users:
        own = counts[u]
        repeat = sorted(own, key=lambda m: (-own[m], -pop[m], m))[:n_repeat]
        score = {}
        for m in candidates:
            if m in own:
                continue
            s = 0.0
            for j in own:
                both = len(users_of[j] & users_of[m])
                if both:
                    s += both / math.sqrt(len(users_of[j]) * len(users_of[m]))
            score[m] = s
        new = sorted(score, key=lambda m: (-round(score[m], 9), -pop[m], m))
        out[u] = (repeat + new)[:k]
    return out


def test_shipped_model_matches_independent_reference_on_real_data():
    raw = load_all()
    snap, _ = build_snapshot(raw, "2026-03-01")
    users = list(snap.users)[::12][:200]                              # 200 users spread across the roster
    model = RepeatKnnBaseline(n_repeat=3).fit(snap)
    got = (model.recommend(users, 5).sort_values(["user_id", "rank"])
           .groupby("user_id")["merchant_id"].agg(list).to_dict())
    ref = reference_lists(snap.history, list(snap.candidate_ids), snap.cutoff, users)
    diff = [u for u in users if got[u] != ref[u]]
    assert not diff, f"{len(diff)} of {len(users)} users differ, e.g. {diff[0]}: {got[diff[0]]} vs {ref[diff[0]]}"
