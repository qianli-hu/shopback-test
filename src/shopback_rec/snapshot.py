"""The single gate between raw data and any model (spec §3).

P02: "how would you ensure PIT" -> everything a model may see is built here, at one cutoff.
P07/P09: supervised training rows are built at *their own* origin (D13, D15).

    build_snapshot(raw, C) -> (Snapshot, Truth)
        Snapshot: history < C, candidates, roster        -> given to models
        Truth:    labels in [C, C + H), new arrivals      -> given ONLY to evaluate()
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from shopback_rec import config
from shopback_rec.data import LeakageError, RawData

# Explicit model-visible schemas: projection drops inherited metadata (e.g. categorical vocabularies
# that could still list future-only ids). Codex impl review v0.6 #2.
EVENT_SCHEMA = {"event_id": str, "event_timestamp": "datetime64[ns]", "user_id": str, "merchant_id": str,
                "sku_id": str, "event_type": str, "order_amount": float}
MERCHANT_SCHEMA = {"merchant_id": str, "category": str, "base_cashback_rate": float, "launch_date": "datetime64[ns]"}


@dataclass(frozen=True)
class Snapshot:
    """Everything a model is allowed to see at cutoff `cutoff`."""
    cutoff: pd.Timestamp
    horizon_end: pd.Timestamp
    history: pd.DataFrame        # interactions with event_timestamp < cutoff
    candidates: pd.DataFrame     # merchant rows (static attributes) eligible for lists
    users: pd.Index              # roster: users with >= 1 event before cutoff
    candidate_rule: str

    @property
    def candidate_ids(self) -> pd.Index:
        return pd.Index(self.candidates["merchant_id"])


@dataclass(frozen=True)
class Truth:
    """What happened in the horizon. Only `evaluate()` may receive this object."""
    cutoff: pd.Timestamp
    horizon_end: pd.Timestamp
    labels: pd.DataFrame         # one row per (user_id, merchant_id): n_clicks, n_orders, gmv
    new_arrivals: pd.Index       # users whose first event is inside the horizon (not in the roster)

    @property
    def fingerprint(self) -> str:
        """Content hash of the labels: binds reports to the exact outcomes they were scored on."""
        lab = self.labels.sort_values(["user_id", "merchant_id"]).reset_index(drop=True)
        return f"{self.cutoff.date()}:{int(pd.util.hash_pandas_object(lab, index=False).sum()) & 0xFFFFFFFFFFFF:012x}"

    def relevant(self, relevance: str) -> dict[str, set[str]]:
        """user_id -> set of relevant merchants (deduplicated) under a hit definition (D8)."""
        lab = self.labels
        if relevance == "any":
            lab = lab[(lab["n_clicks"] + lab["n_orders"]) > 0]
        elif relevance == "order":
            lab = lab[lab["n_orders"] > 0]
        else:
            raise ValueError(f"unknown relevance {relevance!r}; allowed: {config.RELEVANCES}")
        return lab.groupby("user_id")["merchant_id"].agg(set).to_dict()


def as_cutoff(cutoff) -> pd.Timestamp:
    """Cutoffs are naive month-start midnights (D1: lists are generated at 00:00 on the 1st)."""
    c = pd.Timestamp(cutoff)
    if c.tzinfo is not None:
        raise ValueError(f"cutoff must be a naive timestamp (data clock has no timezone), got {c}")
    if c != c.normalize() or not c.is_month_start:
        raise ValueError(f"cutoff must be 00:00 on the 1st of a month, got {c}")
    return c


def build_snapshot(raw: RawData, cutoff, candidate_rule: str = config.CANDIDATE_RULE) -> tuple[Snapshot, Truth]:
    cutoff = as_cutoff(cutoff)
    horizon_end = cutoff + config.HORIZON
    # PIT CRITICAL (D11): labels need data up to horizon_end; refuse if the access level can't see it
    if horizon_end > raw.visible_until:
        raise LeakageError(f"cutoff {cutoff.date()} needs data until {horizon_end.date()}, but access "
                           f"'{raw.access}' only sees until {raw.visible_until.date()}")

    # project onto the explicit schema (plain str ids: a categorical dtype would keep future ids in its vocabulary)
    ev = raw.interactions[list(EVENT_SCHEMA)].astype(EVENT_SCHEMA)
    history = ev[ev["event_timestamp"] < cutoff].copy()                      # PIT CRITICAL: strict <
    horizon = ev[(ev["event_timestamp"] >= cutoff)                           # PIT CRITICAL: [C, C+H)
                 & (ev["event_timestamp"] < horizon_end)]

    m = raw.merchants[list(MERCHANT_SCHEMA)].astype(MERCHANT_SCHEMA)
    if candidate_rule == "announced":    # DECISION D2: launch dates known in advance
        candidates = m[m["launch_date"] < horizon_end]                      # PIT CRITICAL
    elif candidate_rule == "live":       # DECISION D16: sensitivity, only merchants live at the cutoff
        candidates = m[m["launch_date"] < cutoff]                           # PIT CRITICAL
    else:
        raise ValueError("candidate_rule must be 'announced' or 'live'")
    # PIT CRITICAL: no activity-based candidate filter (dropping merchants silent in the horizon = survivorship leak)
    candidates = candidates.sort_values("merchant_id").reset_index(drop=True)

    users = pd.Index(sorted(history["user_id"].unique()), name="user_id")   # PIT CRITICAL: roster known at C

    labels = (horizon.assign(is_click=horizon["event_type"].eq("click"),
                             is_order=horizon["event_type"].eq("order"))
              .groupby(["user_id", "merchant_id"], as_index=False)
              .agg(n_clicks=("is_click", "sum"), n_orders=("is_order", "sum"),
                   gmv=("order_amount", "sum")))
    labels[["n_clicks", "n_orders"]] = labels[["n_clicks", "n_orders"]].astype(int)
    new_arrivals = pd.Index(sorted(set(labels["user_id"]) - set(users)), name="user_id")

    # PIT CRITICAL: belt-and-braces assertions on the boundaries
    if len(history) and history["event_timestamp"].max() >= cutoff:
        raise LeakageError("history contains events at/after cutoff")
    if len(horizon) and not (horizon["event_timestamp"].min() >= cutoff
                             and horizon["event_timestamp"].max() < horizon_end):
        raise LeakageError("labels outside [cutoff, horizon_end)")

    snap = Snapshot(cutoff, horizon_end, history.reset_index(drop=True), candidates, users, candidate_rule)
    return snap, Truth(cutoff, horizon_end, labels, new_arrivals)


# ---- supervised training rows (D13, D15) -------------------------------------------------------

def earliest_allowed_origin() -> pd.Timestamp:
    """First month start at which every feature lookback window is fully covered by data (D15)."""
    t = (config.DATA_START + pd.Timedelta(days=config.MAX_FEATURE_LOOKBACK_DAYS)).normalize()
    return t if t.is_month_start else t + pd.offsets.MonthBegin(1)


def training_origins(eval_cutoff, earliest_origin=None) -> list[pd.Timestamp]:
    """Monthly origins C_i whose label window ends no later than `eval_cutoff` (D13)."""
    eval_cutoff = as_cutoff(eval_cutoff)
    floor = earliest_allowed_origin()
    start = as_cutoff(earliest_origin) if earliest_origin is not None else floor
    if start < floor:
        raise ValueError(f"earliest_origin {start.date()} precedes full feature coverage ({floor.date()})")
    origins = list(pd.date_range(start, eval_cutoff - config.HORIZON, freq="MS"))
    for o in origins:
        # PIT CRITICAL (D13): a training row's label window must end before the list being scored is made
        if o + config.HORIZON > eval_cutoff:
            raise LeakageError(f"origin {o.date()} labels end after eval cutoff {eval_cutoff.date()}")
    return origins


def build_training_folds(raw: RawData, eval_cutoff, earliest_origin=None,
                         candidate_rule: str = config.CANDIDATE_RULE) -> list[tuple[Snapshot, Truth]]:
    """One (Snapshot, Truth) per origin. Features of each row MUST come from its own Snapshot (D13)."""
    # PIT CRITICAL (D13): each fold is built at its own origin, never at eval_cutoff
    return [build_snapshot(raw, o, candidate_rule) for o in training_origins(eval_cutoff, earliest_origin)]
