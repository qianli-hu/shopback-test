"""The logged evaluation runner: the only sanctioned path to val/test labels (D11).

Loads data at the *minimum* access level a cutoff needs, builds the fold, fits, evaluates, and appends
one line to runs/run_log.jsonl (model, params, cutoff, access, headline, git commit).

`fit_and_recommend` is shared with the future-perturbation test (pit.py), so that test exercises
exactly the production path (Codex impl review #2).
"""
from __future__ import annotations

import copy
import json
import subprocess
from datetime import datetime, timezone
from typing import Callable

import pandas as pd

from shopback_rec import config
from shopback_rec.data import _HELD_OUT_KEY, REPO_ROOT, RUNS_DIR, RawData, load_all
from shopback_rec.evaluate import Report, evaluate, validate_ks
from shopback_rec.snapshot import Snapshot, as_cutoff, build_snapshot, build_training_folds



def access_for(cutoff) -> str:
    """Least-privileged access level whose visible data covers the cutoff's label window."""
    horizon_end = as_cutoff(cutoff) + config.HORIZON
    for level in ("train", "val", "test"):
        if horizon_end <= config.ACCESS_VISIBLE_UNTIL[level]:   # PIT CRITICAL: labels are < horizon_end
            return level
    raise ValueError(f"no access level covers {horizon_end.date()}")


def fit_and_recommend(model, raw: RawData, snap: Snapshot, k: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit on the Snapshot (plus own-origin folds if supervised) and return (roster lists, one cold list).

    PIT CRITICAL: nothing from Truth is passed here. The cold list is requested with a placeholder id,
    so it cannot depend on which users arrive in the horizon (D17).
    """
    own = copy.deepcopy(snap)    # isolation: a model mutating its inputs cannot change what the evaluator sees
    if getattr(model, "supervised", False):            # DECISION D13: rows built at their own origins
        folds = build_training_folds(raw, snap.cutoff, getattr(model, "earliest_origin", None), snap.candidate_rule)
        model.fit(own, folds)
    else:
        model.fit(own)
    recs = model.recommend(list(snap.users), k)
    cold = model.recommend([config.COLD_USER], k)
    return recs, cold


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "uncommitted"


def run_models(models: dict[str, Callable[[], object]], cutoff, *, params: dict | None = None,
               candidate_rule: str = config.CANDIDATE_RULE, log: bool = True, ks=config.KS, **eval_kwargs) -> dict[str, Report]:
    """Evaluate several models on ONE fold from ONE data load (needed for the one-shot test set, D11)."""
    cutoff = as_cutoff(cutoff)
    validate_ks(ks)                                    # preflight: fail before any held-out data is opened
    if candidate_rule not in ("announced", "live"):
        raise ValueError("candidate_rule must be 'announced' or 'live'")
    access = access_for(cutoff)
    raw = load_all(access=access, unlock=_HELD_OUT_KEY)          # PIT CRITICAL (D11): minimum access, loaded once
    snap, truth = build_snapshot(raw, cutoff, candidate_rule)
    reports = {}
    for name, make_model in models.items():
        recs, cold = fit_and_recommend(make_model(), raw, snap, max(ks))   # models never get raw data or Truth
        report = evaluate(recs, snap, truth, cold_list=cold, ks=ks, **eval_kwargs)
        reports[name] = report
        if log:
            RUNS_DIR.mkdir(exist_ok=True)
            head = {rel: report.headline(rel) for rel in config.RELEVANCES}
            rec = {"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": name,
                   "params": params or {}, "cutoff": str(cutoff.date()), "access": access,
                   "candidate_rule": candidate_rule, "git": _git_commit(),
                   **{f"{rel}:recall@{config.HEADLINE_K}": [round(h["mean"], 4), round(h["ci_lo"], 4), round(h["ci_hi"], 4)]
                      for rel, h in head.items()},
                   **{k: v for k, v in report.diagnostics.items() if k.endswith("n_evaluable")}}
            with (RUNS_DIR / "run_log.jsonl").open("a") as f:
                f.write(json.dumps(rec, default=str) + "\n")
    return reports


def run(make_model: Callable[[], object], cutoff, *, name: str, params: dict | None = None,
        candidate_rule: str = config.CANDIDATE_RULE, log: bool = True, ks=config.KS, **eval_kwargs) -> Report:
    return run_models({name: make_model}, cutoff, params=params, candidate_rule=candidate_rule, log=log, ks=ks,
                      **eval_kwargs)[name]
