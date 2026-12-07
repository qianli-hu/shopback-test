"""Single source of truth for dates, split, access levels and decision flags.

Every constant cites the decision that set it (docs/decisions.md). Nothing here is derived from
full-log EDA; dates come from the brief and the agreed split (P02, P06, P09).
"""
from __future__ import annotations

import pandas as pd

# ---- data window -----------------------------------------------------------------------------
DATA_START = pd.Timestamp("2025-06-01")
DATA_END = pd.Timestamp("2026-06-01")            # exclusive: last event is 2026-05-31

# ---- prediction task ---------------------------------------------------------------------------
HORIZON = pd.DateOffset(months=1)                # DECISION D1: one calendar month
KS = (1, 3, 5, 10)                               # DECISION D4: K values reported
BLEND_WEIGHTS = (1, 2, 3, 5)                     # DECISION D21: discovery weights reported (sensitivity)
BLEND_W = 3                                      # DECISION D21: a new-merchant hit is worth 3x a repeat hit (gate)
HEADLINE_K = 5                                   # DECISION D4: product constraint (top-5)
K_MAX = max(KS)                                  # models must return this many per user
RELEVANCES = ("any", "order")                    # DECISION D8: (a) any interaction = headline, (b1) order
COLD_USER = "__cold_user__"                      # DECISION D17: placeholder id for "unknown at the cutoff"

# ---- split (DECISION D6, D10) ------------------------------------------------------------------
TRAIN_CUTOFFS = tuple(pd.Timestamp(d) for d in ("2026-01-01", "2026-02-01", "2026-03-01"))
VAL_CUTOFF = pd.Timestamp("2026-04-01")
TEST_CUTOFF = pd.Timestamp("2026-05-01")
PROD_CUTOFF = pd.Timestamp("2026-06-01")

# ---- data access freeze (DECISION D11) ---------------------------------------------------------
# PIT CRITICAL: each access level can only see interactions strictly before this instant.
ACCESS_VISIBLE_UNTIL = {
    "train": VAL_CUTOFF,     # default: all analysis/modelling
    "val": TEST_CUTOFF,      # evaluation runner only
    "test": DATA_END,        # single final run, needs explicit unlock
}
TEST_UNLOCK_ENV = "SHOPBACK_UNLOCK_TEST"        # test: env + runner + one-shot lock (runs/test_run.lock)
EDA_UNLOCK_ENV = "SHOPBACK_UNLOCK_EDA"          # pre-freeze EDA notebook only

# ---- candidates ----------------------------------------------------------------------------------
CANDIDATE_RULE = "announced"   # DECISION D2: launch_date < C + H.  "live" (launch_date < C) = D16 sensitivity

# ---- repeats ---------------------------------------------------------------------------------
ALLOW_REPEAT_MERCHANTS = True  # DECISION D3 (provisional, revisit: FW5). False => evaluator rejects repeats

# ---- supervised training rows (DECISION D13, D15) ---------------------------------------------
MAX_FEATURE_LOOKBACK_DAYS = 90  # longest feature window; earliest training origin = first month fully covered

# ---- exploration slot for new merchants (DECISION D25) -------------------------------------------
EXPLORE_RANK = 5                 # the new merchant takes this position in the list
EXPLORE_ACTIVE_WINDOW_DAYS = 30  # "active user" = at least EXPLORE_MIN_EVENTS events in this window before the cutoff
EXPLORE_MIN_EVENTS = 3

# ---- segments (DECISION D12) ---------------------------------------------------------------------
VALUE_WINDOW_DAYS = 90
WHALE_QUANTILE = 0.90
MIN_SEGMENT_N = 100             # below this a segment is reported but flagged "not interpretable"

# ---- uncertainty -----------------------------------------------------------------------------
N_BOOTSTRAP = 1000
SEED = 20260601

# ---- external tables (DECISION D5) ---------------------------------------------------------------
# Inferred snapshot time of the affinity export (EDA §8).
EXTERNAL_AS_OF = {"user_merchant_affinity": pd.Timestamp("2026-06-01")}
BANNED_EXTERNAL = {"user_merchant_affinity"}  # DECISION D5: refused unconditionally in the current eval
