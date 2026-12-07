"""Evaluator: list contract, metrics, uncertainty, slices, diagnostics (spec §4-§8).

P02: "eval framework is the most crucial thing" · P04: hit definitions, segments, no padding (D7)
Codex review M-2..M-5: both denominators, unconditional hit rate, original ranks in slices, validation.

The evaluator NEVER pads or repairs a list: malformed output raises ContractError (D7).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from shopback_rec import config
from shopback_rec.metrics import METRICS, blended_value, blended_value_normalised, recall_ceiling, user_metrics
from shopback_rec.segments import positive_flags, user_segments
from shopback_rec.snapshot import Snapshot, Truth

REC_COLUMNS = ("user_id", "merchant_id", "rank")
SLICE_METRICS = ("recall", "ndcg", f"value_w{config.BLEND_W:g}")
VALUE_METRICS = tuple(f"value_w{w:g}" for w in config.BLEND_WEIGHTS)   # D21 blended lane
GATE_METRIC = f"value_w{config.BLEND_W:g}"                               # D21: the gate
NORM_METRIC = f"nvalue_w{config.BLEND_W:g}"                              # D24: normalised monitor


class ContractError(ValueError):
    """A model's output violates the list contract (exactly K unique candidate merchants per user)."""


# ---- contract ----------------------------------------------------------------------------------

def validate_recs(recs: pd.DataFrame, users, candidate_ids, k: int,
                  history_pairs: set | None = None) -> dict[str, list[str]]:
    """Check the list contract; return user_id -> merchant ids ordered by rank. DECISION D7."""
    missing_cols = [c for c in REC_COLUMNS if c not in recs.columns]
    if missing_cols:
        raise ContractError(f"missing columns {missing_cols}")
    if recs[list(REC_COLUMNS)].isna().any().any():
        raise ContractError("null user_id / merchant_id / rank")
    if "score" in recs.columns and not np.isfinite(recs["score"].to_numpy(dtype=float)).all():
        raise ContractError("non-finite scores")
    want, got = set(users), set(recs["user_id"])
    if want - got:
        raise ContractError(f"{len(want - got)} users without a list, e.g. {sorted(want - got)[:3]}")
    if got - want:
        raise ContractError(f"{len(got - want)} unexpected users, e.g. {sorted(got - want)[:3]}")
    counts = recs.groupby("user_id").size()
    if (counts != k).any():
        raise ContractError(f"lists must have exactly {k} items; got sizes {sorted(counts.unique())}")
    if recs.duplicated(["user_id", "merchant_id"]).any():
        raise ContractError("duplicate merchant in a user's list")
    ranks = pd.to_numeric(recs["rank"], errors="coerce")
    if ranks.isna().any() or (ranks != ranks.round()).any():
        raise ContractError("ranks must be integers")
    if recs.assign(rank=ranks).duplicated(["user_id", "rank"]).any() or not ranks.between(1, k).all():
        raise ContractError(f"ranks must be exactly 1..{k} per user")
    bad = ~recs["merchant_id"].isin(set(candidate_ids))
    if bad.any():
        raise ContractError(f"{int(bad.sum())} recommended merchants are not candidates at this cutoff")
    if not config.ALLOW_REPEAT_MERCHANTS and history_pairs:  # DECISION D3
        rep = [p in history_pairs for p in zip(recs["user_id"], recs["merchant_id"])]
        if any(rep):
            raise ContractError("repeat merchants recommended while ALLOW_REPEAT_MERCHANTS=False (D3)")
    ordered = recs.assign(rank=ranks.astype(int)).sort_values(["user_id", "rank"])
    if "score" in ordered.columns:   # tie policy: score descending, ties broken by merchant_id ascending
        prev_s = ordered.groupby("user_id")["score"].shift()
        prev_m = ordered.groupby("user_id")["merchant_id"].shift()
        bad = prev_s.notna() & ((ordered["score"] > prev_s) | ((ordered["score"] == prev_s) & (ordered["merchant_id"] < prev_m)))
        if bad.any():
            raise ContractError("ranks must follow score descending, ties by merchant_id ascending")
    return ordered.groupby("user_id")["merchant_id"].agg(list).to_dict()


def validate_ks(ks) -> None:
    ks = list(ks)
    if not ks or len(set(ks)) != len(ks) or not all(isinstance(k, int) and k > 0 for k in ks):
        raise ValueError(f"ks must be unique positive integers, got {ks}")
    if config.HEADLINE_K not in ks:
        raise ValueError(f"ks must include the headline K={config.HEADLINE_K}")


# ---- uncertainty ---------------------------------------------------------------------------------

def _boot_ci(values: np.ndarray, rng: np.random.Generator, n_boot: int) -> tuple[float, float]:
    """95% percentile CI of the mean, resampling users (spec §5)."""
    if len(values) == 0:
        return float("nan"), float("nan")
    idx = rng.integers(0, len(values), size=(n_boot, len(values)))
    lo, hi = np.percentile(values[idx].mean(axis=1), [2.5, 97.5])
    return float(lo), float(hi)


# ---- report ------------------------------------------------------------------------------------

@dataclass
class Report:
    cutoff: pd.Timestamp
    candidate_rule: str
    summary: pd.DataFrame          # relevance, k, metric, mean, ci_lo, ci_hi, n_users
    slices: pd.DataFrame           # relevance, dimension, segment, metric, mean, ci_lo, ci_hi, n_users, n_positives, interpretable
    per_user: pd.DataFrame         # user_id, relevance, k, <metrics>, ceiling
    diagnostics: dict = field(default_factory=dict)
    new_arrivals: pd.DataFrame | None = None

    def gate(self, relevance: str = "any", k: int = config.HEADLINE_K) -> dict:
        """D21 gate: blended value@5 at w = BLEND_W (other metrics are monitors)."""
        return self.headline(relevance, GATE_METRIC, k)

    def headline(self, relevance: str = "any", metric: str = "recall", k: int = config.HEADLINE_K) -> dict:
        s = self.summary
        row = s[(s["relevance"] == relevance) & (s["k"] == k) & (s["metric"] == metric)]
        if row.empty:   # e.g. a fold with no orders: report "unavailable" with zero support, never crash
            return {"relevance": relevance, "k": k, "metric": metric, "mean": float("nan"),
                    "ci_lo": float("nan"), "ci_hi": float("nan"), "n_users": 0}
        return row.iloc[0].to_dict()

    def table(self, k: int = config.HEADLINE_K) -> pd.DataFrame:
        s = self.summary[self.summary["k"] == k].copy()
        s["value"] = s.apply(lambda r: f"{r['mean']:.3f} [{r['ci_lo']:.3f}, {r['ci_hi']:.3f}]", axis=1)
        return s.pivot(index="metric", columns="relevance", values="value").reindex(
            [GATE_METRIC, NORM_METRIC, *[v for v in VALUE_METRICS if v != GATE_METRIC], *METRICS, "ceiling"])


# ---- evaluate ------------------------------------------------------------------------------------

def evaluate(recs: pd.DataFrame, snap: Snapshot, truth: Truth, *, cold_list: pd.DataFrame | None = None,
             ks=config.KS, relevances=config.RELEVANCES, n_boot: int = config.N_BOOTSTRAP,
             seed: int = config.SEED) -> Report:
    """`cold_list`: ONE list for config.COLD_USER, produced before Truth was consulted (D17).
    It is applied to every new arrival (users first seen in the horizon) on a separate line: zero-shot."""
    # PIT CRITICAL: outcomes must belong to the same fold as the lists (Codex impl review #3)
    if (truth.cutoff, truth.horizon_end) != (snap.cutoff, snap.horizon_end):
        raise ContractError(f"Truth is for [{truth.cutoff.date()}, {truth.horizon_end.date()}) but the Snapshot "
                            f"is for [{snap.cutoff.date()}, {snap.horizon_end.date()})")
    validate_ks(ks)
    k_max, hk = max(ks), config.HEADLINE_K
    cand = set(snap.candidate_ids)
    if len(cand) < k_max:
        raise ContractError(f"only {len(cand)} candidates < K={k_max}")
    history_pairs = set(zip(snap.history["user_id"], snap.history["merchant_id"]))
    lists = validate_recs(recs, snap.users, cand, k_max, history_pairs)
    roster = set(snap.users)
    rng = np.random.default_rng(seed)

    # per-user metrics: evaluable = roster users with >= 1 positive (D9, D17); new arrivals scored separately
    rows = []
    relevant = {}
    seen_by_user = snap.history.groupby("user_id")["merchant_id"].agg(set).to_dict()
    for rel in relevances:
        relevant[rel] = {u: s for u, s in truth.relevant(rel).items() if u in roster}
        for u, r_u in relevant[rel].items():
            for k in ks:
                seen = seen_by_user.get(u, set())
                rows.append({"user_id": u, "relevance": rel, "k": k, **user_metrics(lists[u], r_u, k),
                             "ceiling": recall_ceiling(r_u, cand, k),
                             **{f"value_w{w:g}": blended_value(lists[u], r_u, seen, k, w) for w in config.BLEND_WEIGHTS},
                             NORM_METRIC: blended_value_normalised(lists[u], r_u, seen, k, config.BLEND_W)})
    per_user = pd.DataFrame(rows, columns=["user_id", "relevance", "k", *METRICS, "ceiling", *VALUE_METRICS, NORM_METRIC])

    summary_rows = []
    for (rel, k), g in per_user.groupby(["relevance", "k"], sort=False):
        for metric in (*METRICS, "ceiling", *VALUE_METRICS, NORM_METRIC):
            v = g[metric].to_numpy(dtype=float)
            lo, hi = _boot_ci(v, rng, n_boot)
            summary_rows.append({"relevance": rel, "k": k, "metric": metric, "mean": v.mean(),
                                 "ci_lo": lo, "ci_hi": hi, "n_users": len(v)})
    summary = pd.DataFrame(summary_rows, columns=["relevance", "k", "metric", "mean", "ci_lo", "ci_hi", "n_users"])

    # slices at the headline K (D12): user segments + positive-level slices using ORIGINAL list ranks
    seg = user_segments(snap)
    pos = positive_flags(snap, truth)
    slice_rows = []
    head = per_user[per_user["k"] == hk]
    for dim in ("activity", "value"):
        joined = head.join(seg[dim], on="user_id")
        for (rel, segment), g in joined.groupby(["relevance", dim]):
            for metric in SLICE_METRICS:
                v = g[metric].to_numpy(dtype=float)
                lo, hi = _boot_ci(v, rng, n_boot)
                slice_rows.append({"relevance": rel, "dimension": dim, "segment": segment, "metric": metric,
                                   "mean": v.mean(), "ci_lo": lo, "ci_hi": hi, "n_users": len(v),
                                   "n_positives": np.nan, "interpretable": len(v) >= config.MIN_SEGMENT_N})
    masks = {"repeat": pos["is_repeat"], "discovery": ~pos["is_repeat"],
             "cold_merchant": pos["is_cold_merchant"], "established_merchant": ~pos["is_cold_merchant"]}
    for rel in relevances:
        is_pos = (pos["n_clicks"] + pos["n_orders"] > 0) if rel == "any" else (pos["n_orders"] > 0)
        in_roster = pos["user_id"].isin(roster)
        for name, mask in masks.items():
            sub = pos[is_pos & in_roster & mask]
            by_user = sub.groupby("user_id")["merchant_id"].agg(set)
            v = np.array([len(set(lists[u][:hk]) & s) / len(s) for u, s in by_user.items()], dtype=float)
            lo, hi = _boot_ci(v, rng, n_boot)
            slice_rows.append({"relevance": rel, "dimension": "positive_type", "segment": name, "metric": "recall",
                               "mean": v.mean() if len(v) else float("nan"), "ci_lo": lo, "ci_hi": hi,
                               "n_users": len(v), "n_positives": len(sub),
                               "interpretable": len(v) >= config.MIN_SEGMENT_N})
    slices = pd.DataFrame(slice_rows)

    # diagnostics: denominators, exclusions, reachability, beyond-accuracy
    top_hk = {u: lst[:hk] for u, lst in lists.items()}
    slots = [(u, m) for u, lst in top_hk.items() for m in lst]
    seen_merchants = set(snap.history["merchant_id"])
    head_merchants = set(snap.history["merchant_id"].value_counts().index[:10])
    diag = {
        "cutoff": str(snap.cutoff.date()), "horizon_end": str(snap.horizon_end.date()),
        "truth_fingerprint": truth.fingerprint,
        "candidate_rule": snap.candidate_rule, "n_roster": len(roster), "n_candidates": len(cand),
        "n_new_arrivals": len(truth.new_arrivals),
        f"coverage@{hk}": len({m for _, m in slots}) / len(cand),
        f"repeat_slot_share@{hk}": float(np.mean([p in history_pairs for p in slots])),
        f"cold_merchant_slot_share@{hk}": float(np.mean([m not in seen_merchants for _, m in slots])),
        f"head10_slot_share@{hk}": float(np.mean([m in head_merchants for _, m in slots])),
    }
    for rel in relevances:
        r = relevant[rel]
        diag[f"{rel}:n_evaluable"] = len(r)
        diag[f"{rel}:n_not_evaluable"] = len(roster) - len(r)       # roster users with no positive of this type
        hits = [(u, m) for u, s in r.items() for m in top_hk[u] if m in s]
        diag[f"{rel}:n_hits@{hk}"] = len(hits)
        diag[f"{rel}:repeat_hit_share@{hk}"] = (float(np.mean([p in history_pairs for p in hits]))
                                                if hits else float("nan"))
        diag[f"{rel}:n_positives"] = int(sum(len(s) for s in r.values()))
        diag[f"{rel}:n_unreachable_positives"] = int(sum(len(s - cand) for s in r.values()))
        # failed lists: evaluable users with zero hits in the top-K (P14: replaces HitRate)
        diag[f"{rel}:zero_hit_share@{hk}"] = float((head.loc[head["relevance"] == rel, "recall"] == 0).mean())

    # new arrivals = users first seen in the horizon: zero-shot test of the cold list, apart from the headline
    new_df = None
    if cold_list is not None:
        cold = validate_recs(cold_list, [config.COLD_USER], cand, k_max)[config.COLD_USER]
        arrivals = set(truth.new_arrivals)
        new_rows = []
        for rel in relevances:
            for u, r_u in truth.relevant(rel).items():
                if u in arrivals:
                    new_rows.append({"user_id": u, "relevance": rel, **user_metrics(cold, r_u, hk)})
        new_df = pd.DataFrame(new_rows, columns=["user_id", "relevance", *METRICS])
    return Report(snap.cutoff, snap.candidate_rule, summary, slices, per_user, diag, new_df)


def paired_compare(a: Report, b: Report, relevance: str = "any", metric: str = "recall",
                   k: int = config.HEADLINE_K, n_boot: int = config.N_BOOTSTRAP, seed: int = config.SEED) -> dict:
    """Mean per-user delta (a - b) with a paired bootstrap CI on the same users and cutoff (spec §5)."""
    if (a.cutoff, a.candidate_rule) != (b.cutoff, b.candidate_rule):
        raise ValueError("paired comparison needs the same fold (cutoff and candidate rule)")
    if a.diagnostics.get("truth_fingerprint") != b.diagnostics.get("truth_fingerprint"):
        raise ValueError("paired comparison needs reports scored on identical outcomes (truth fingerprint differs)")
    def sel(r: Report) -> pd.Series:
        pu = r.per_user
        sel_ = pu[(pu["relevance"] == relevance) & (pu["k"] == k)]
        if sel_["user_id"].duplicated().any():
            raise ValueError("pairing keys must be unique per user")
        return sel_.set_index("user_id")[metric]

    pa, pb = sel(a), sel(b)
    if set(pa.index) != set(pb.index):   # never silently drop users
        raise ValueError("paired comparison needs identical evaluable users")
    pb = pb.reindex(pa.index)
    d = (pa - pb).to_numpy(dtype=float)
    lo, hi = _boot_ci(d, np.random.default_rng(seed), n_boot)
    return {"relevance": relevance, "metric": f"{metric}@{k}", "n_users": len(d), "mean_a": float(pa.mean()),
            "mean_b": float(pb.mean()), "delta": float(d.mean()), "ci_lo": lo, "ci_hi": hi}
