"""Raw-data loading: schema checks + the val/test access freeze (D11) + the external-table guard (D5).

P01: "identify schemas, primary keys, missing values, duplicates" -> checks re-run on every load.
P06: "freeze out usage using val/test data" -> `load_all()` defaults to train-period interactions only.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from shopback_rec import config

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
FIG_DIR = REPO_ROOT / "reports" / "figures"
RUNS_DIR = REPO_ROOT / "runs"

CATEGORIES = {"Travel", "Marketplace", "Electronics", "Fashion", "Food", "Health"}
EVENT_TYPES = {"click", "order"}
ACCESS_LEVELS = ("train", "val", "test")

# Private capability object: only runner.run imports it. Not a guessable string (Codex impl v0.6 #1).
_HELD_OUT_KEY = object()


class LeakageError(AssertionError):
    """Raised whenever an operation would let post-cutoff information reach a model or analysis."""


@dataclass(frozen=True)
class RawData:
    interactions: pd.DataFrame
    merchants: pd.DataFrame
    access: str
    visible_until: pd.Timestamp                  # interactions are strictly before this instant
    affinity: Optional[pd.DataFrame] = None      # only for the pre-freeze EDA notebook


def _read_interactions(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    return pd.read_csv(
        raw_dir / "interactions.csv",
        # explicit dtypes for every column: frozen rows cannot influence how visible rows are parsed
        dtype={"event_id": str, "user_id": str, "merchant_id": str, "sku_id": str, "event_type": str,
               "order_amount": float, "event_timestamp": str},
    ).assign(event_timestamp=lambda d: pd.to_datetime(d["event_timestamp"], format="%Y-%m-%dT%H:%M:%S"))


def _read_merchants(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    return pd.read_csv(raw_dir / "merchants.csv", dtype={"merchant_id": str, "category": str},
                       parse_dates=["launch_date"])


def _load_affinity(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    return pd.read_csv(raw_dir / "user_merchant_affinity.csv", dtype={"user_id": str, "merchant_id": str})


def validate(d: RawData) -> list[str]:
    """Failed integrity checks on the *visible* data (empty list = all good). Mirrors EDA §2-3."""
    i, m, a = d.interactions, d.merchants, d.affinity
    fails: list[str] = []

    def check(cond: bool, msg: str) -> None:
        if not cond:
            fails.append(msg)

    check(i["event_id"].is_unique, "interactions.event_id not unique")
    check(m["merchant_id"].is_unique, "merchants.merchant_id not unique")
    check(set(i["event_type"].unique()) <= EVENT_TYPES, "unexpected event_type values")
    check(set(m["category"].unique()) <= CATEGORIES, "unexpected merchant category")
    check(i["event_timestamp"].notna().all(), "unparseable event_timestamp")
    is_order = i["event_type"].eq("order")
    check(i.loc[is_order, "order_amount"].notna().all(), "order without order_amount")
    check(i.loc[~is_order, "order_amount"].isna().all(), "click with order_amount")
    check((i.loc[is_order, "order_amount"] > 0).all(), "non-positive order_amount")
    check(set(i["merchant_id"]) <= set(m["merchant_id"]), "interactions reference unknown merchant")
    check((i["sku_id"].str[:5] == i["merchant_id"]).all(), "sku_id prefix does not match merchant_id")
    launch = i["merchant_id"].map(m.set_index("merchant_id")["launch_date"])
    check((i["event_timestamp"] >= launch).all(), "event before merchant launch_date")
    check((i["event_timestamp"] < d.visible_until).all(), "event beyond access boundary")
    if a is not None:
        check(not a.duplicated(["user_id", "merchant_id"]).any(), "affinity (user_id, merchant_id) not unique")
        check(set(a["merchant_id"]) <= set(m["merchant_id"]), "affinity references unknown merchant")
    return fails


def _log_access(access: str, visible_until: pd.Timestamp) -> None:
    """Append val/test/EDA data access to an audit log (D11)."""
    RUNS_DIR.mkdir(exist_ok=True)
    rec = {"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "access": access,
           "visible_until": str(visible_until)}
    with (RUNS_DIR / "data_access_log.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")


def load_all(access: str = "train", raw_dir: Path = RAW_DIR, strict: bool = True, *, unlock: object = None) -> RawData:
    """Load raw data at an access level. DECISION D11: the default hides val/test interactions.

    - "train": events < 2026-04-01 (all analysis and modelling)
    - "val":   events < 2026-05-01 (only runner.run, which holds the private unlock key)
    - "test":  full log; runner + env SHOPBACK_UNLOCK_TEST=1 + one-shot lock (a second test run is refused)
    """
    if access not in ACCESS_LEVELS:
        raise ValueError(f"access must be one of {ACCESS_LEVELS}")
    # PIT CRITICAL (D11): held-out data is only reachable through explicit, logged unlocks
    if access in ("val", "test") and unlock is not _HELD_OUT_KEY:
        raise PermissionError(f"'{access}' data is only opened by runner.run (D11)")
    if access == "test":
        if os.environ.get(config.TEST_UNLOCK_ENV) != "1":
            raise PermissionError(f"test data is locked; set {config.TEST_UNLOCK_ENV}=1 for the single final run")
        RUNS_DIR.mkdir(exist_ok=True)
        try:   # one-shot: atomic create; a second test run is refused
            with (RUNS_DIR / "test_run.lock").open("x") as f:
                f.write(datetime.now(timezone.utc).isoformat(timespec="seconds"))
        except FileExistsError:
            raise PermissionError("the test set has already been used once (runs/test_run.lock)") from None
    interactions, merchants = _read_interactions(raw_dir), _read_merchants(raw_dir)
    visible_until = config.ACCESS_VISIBLE_UNTIL[access]
    # PIT CRITICAL (D11): drop every interaction the access level may not see, before anything else runs
    interactions = interactions[interactions["event_timestamp"] < visible_until].reset_index(drop=True)
    if access != "train":
        _log_access(access, visible_until)

    d = RawData(interactions, merchants, access, visible_until)
    fails = validate(d)
    if fails and strict:
        raise ValueError("Raw data validation failed:\n- " + "\n- ".join(fails))
    return d


def load_external(name: str, cutoff: pd.Timestamp, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """External snapshot tables must be older than the cutoff they are used at (spec §3, D5)."""
    if name in config.BANNED_EXTERNAL:   # PIT CRITICAL (D5): affinity is used nowhere, at any cutoff
        raise LeakageError(f"{name} is banned from the current evaluation (D5)")
    as_of = config.EXTERNAL_AS_OF[name]
    # PIT CRITICAL (D5): a table built at/after the cutoff carries the future -> refuse it
    if as_of >= pd.Timestamp(cutoff):
        raise LeakageError(f"{name} has as_of={as_of.date()} >= cutoff={pd.Timestamp(cutoff).date()}; refused")
    return pd.read_csv(raw_dir / f"{name}.csv", dtype={"user_id": str, "merchant_id": str})


def load_pre_freeze_eda(raw_dir: Path = RAW_DIR) -> RawData:
    """LEGACY: full log + affinity for the EDA notebook written before the freeze (D11). Not for new work.

    Separate from load_all so no access level of the evaluation can reach it. Needs SHOPBACK_UNLOCK_EDA=1
    and is logged. It deliberately ignores the test lock: the EDA already saw everything before the freeze.
    """
    if os.environ.get(config.EDA_UNLOCK_ENV) != "1":
        raise PermissionError(f"pre-freeze EDA access needs {config.EDA_UNLOCK_ENV}=1")
    _log_access("eda_pre_freeze", config.DATA_END)
    return RawData(_read_interactions(raw_dir), _read_merchants(raw_dir), "eda_pre_freeze",
                   config.DATA_END, _load_affinity(raw_dir))
