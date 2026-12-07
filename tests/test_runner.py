"""Runner = the production path: least-privilege access, no future ids reach the model, one-shot test lock."""
import pandas as pd
import pytest

from conftest import C, _events, _merchants
from shopback_rec import config, data, runner
from shopback_rec.sanity import RandomRecommender


class _Spy(RandomRecommender):
    seen_ids: list = []

    def recommend(self, user_ids, k):
        _Spy.seen_ids.extend(user_ids)
        return super().recommend(user_ids, k)


def test_run_uses_least_privilege_and_hides_new_arrivals(raw, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(runner, "load_all", lambda access, **kw: calls.append((access, kw.get("unlock") is data._HELD_OUT_KEY)) or raw)
    monkeypatch.setattr(runner, "RUNS_DIR", tmp_path)
    _Spy.seen_ids = []
    rep = runner.run(_Spy, C, name="spy", ks=(1, 3, 5, 10), n_boot=10)
    assert calls == [("train", True)]                  # Mar fold fits train access
    assert {"U3", "U5"}.isdisjoint(_Spy.seen_ids)                      # D17: arrivals never reach the model
    assert config.COLD_USER in _Spy.seen_ids
    assert set(rep.new_arrivals["user_id"]) == {"U3", "U5"}
    assert (tmp_path / "run_log.jsonl").exists()


def _write(tmp_path):
    ev = _events().iloc[:1].copy()
    ev["merchant_id"], ev["sku_id"] = "M0001", "M0001-S01"
    ev.to_csv(tmp_path / "interactions.csv", date_format="%Y-%m-%dT%H:%M:%S", index=False)
    m = _merchants().iloc[:1].assign(merchant_id="M0001", category="Food")
    m.to_csv(tmp_path / "merchants.csv", index=False)


def test_held_out_access_needs_runner_unlock(tmp_path, monkeypatch):
    _write(tmp_path)
    monkeypatch.setenv(config.TEST_UNLOCK_ENV, "1")
    for level in ("val", "test"):
        with pytest.raises(PermissionError):
            data.load_all(access=level, raw_dir=tmp_path)
    for level in ("val", "test"):                                       # a guessed string is not the key
        with pytest.raises(PermissionError):
            data.load_all(access=level, raw_dir=tmp_path, unlock="runner")
    monkeypatch.delenv(config.EDA_UNLOCK_ENV, raising=False)
    with pytest.raises(PermissionError):
        data.load_pre_freeze_eda(raw_dir=tmp_path)


def test_test_set_is_one_shot(tmp_path, monkeypatch):
    _write(tmp_path)
    monkeypatch.setattr(data, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setenv(config.TEST_UNLOCK_ENV, "1")
    data.load_all(access="test", raw_dir=tmp_path, unlock=data._HELD_OUT_KEY)
    with pytest.raises(PermissionError, match="already been used"):
        data.load_all(access="test", raw_dir=tmp_path, unlock=data._HELD_OUT_KEY)
