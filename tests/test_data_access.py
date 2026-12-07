"""Val/test freeze (D11) and external-table guard (D5) on the real files. Train access only."""
import pandas as pd
import pytest

from shopback_rec import config
from shopback_rec.data import LeakageError, load_all, load_external
from shopback_rec.runner import access_for
from shopback_rec.snapshot import build_snapshot


@pytest.fixture(scope="module")
def train_raw():
    return load_all()


def test_default_access_is_train_only(train_raw):
    assert train_raw.access == "train"
    assert train_raw.interactions["event_timestamp"].max() < config.VAL_CUTOFF
    assert train_raw.affinity is None


def test_test_access_needs_explicit_unlock(monkeypatch):
    monkeypatch.delenv(config.TEST_UNLOCK_ENV, raising=False)
    with pytest.raises(PermissionError):
        load_all(access="test")


@pytest.mark.parametrize("cutoff", [*config.TRAIN_CUTOFFS, config.VAL_CUTOFF, config.TEST_CUTOFF, config.PROD_CUTOFF])
def test_affinity_refused_at_every_cutoff(cutoff):  # D5
    with pytest.raises(LeakageError):
        load_external("user_merchant_affinity", cutoff)


def test_train_access_cannot_build_the_val_fold(train_raw):
    with pytest.raises(LeakageError):
        build_snapshot(train_raw, config.VAL_CUTOFF)


def test_runner_uses_least_privilege():
    assert access_for("2026-03-01") == "train"
    assert access_for(config.VAL_CUTOFF) == "val"
    assert access_for(config.TEST_CUTOFF) == "test"
