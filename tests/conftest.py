"""Tiny hand-built dataset with known answers (P04 notes: "small synthetic examples with manually
verified expected outputs"). Cutoff C = 2026-03-01, horizon = March 2026.

Merchants: M1-M3, M6-M11 launched 2024 · M4 launches 2026-03-15 (inside horizon) · M5 launches 2026-04-10.
History (< C):  U1: M1 order(40) 01-10, M1 click 02-01, M2 click 02-20, M3 click 02-28 23:59:59
                U2: M3 click 01-05, M2 order(300) 02-27        U4: M1 click 2025-12-01
Horizon:        U1: M2 click at exactly 03-01 00:00:00, M4 order(25) 03-20
                U2: M6 click 03-10, M2 order(50) 03-31 23:59:59
                U3: M1 click 03-05 (new arrival) · U5: M2 click 03-07 (new arrival)
Beyond horizon: U1: M3 click at exactly 04-01 00:00:00
"""
import pandas as pd
import pytest

from shopback_rec.data import RawData

C = pd.Timestamp("2026-03-01")


def _merchants() -> pd.DataFrame:
    rows = [(f"M{i}", "Food", 0.05, "2024-01-01") for i in (1, 2, 3, 6, 7, 8, 9, 10, 11)]
    rows += [("M4", "Travel", 0.08, "2026-03-15"), ("M5", "Health", 0.07, "2026-04-10")]
    m = pd.DataFrame(rows, columns=["merchant_id", "category", "base_cashback_rate", "launch_date"])
    m["launch_date"] = pd.to_datetime(m["launch_date"])
    return m.sort_values("merchant_id").reset_index(drop=True)


def _events() -> pd.DataFrame:
    rows = [
        ("U1", "M1", "order", "2026-01-10 10:00:00", 40.0),
        ("U1", "M1", "click", "2026-02-01 10:00:00", None),
        ("U1", "M2", "click", "2026-02-20 10:00:00", None),
        ("U1", "M3", "click", "2026-02-28 23:59:59", None),
        ("U2", "M3", "click", "2026-01-05 10:00:00", None),
        ("U2", "M2", "order", "2026-02-27 10:00:00", 300.0),
        ("U4", "M1", "click", "2025-12-01 10:00:00", None),
        ("U1", "M2", "click", "2026-03-01 00:00:00", None),
        ("U1", "M4", "order", "2026-03-20 10:00:00", 25.0),
        ("U2", "M6", "click", "2026-03-10 10:00:00", None),
        ("U2", "M2", "order", "2026-03-31 23:59:59", 50.0),
        ("U3", "M1", "click", "2026-03-05 10:00:00", None),
        ("U5", "M2", "click", "2026-03-07 10:00:00", None),
        ("U1", "M3", "click", "2026-04-01 00:00:00", None),
    ]
    e = pd.DataFrame(rows, columns=["user_id", "merchant_id", "event_type", "event_timestamp", "order_amount"])
    e["event_timestamp"] = pd.to_datetime(e["event_timestamp"])
    e.insert(0, "event_id", [f"E{i:03d}" for i in range(len(e))])
    e["sku_id"] = e["merchant_id"] + "-S01"
    return e


@pytest.fixture
def raw() -> RawData:
    return RawData(_events(), _merchants(), access="val", visible_until=pd.Timestamp("2026-05-01"))


def lists_frame(lists: dict[str, list[str]]) -> pd.DataFrame:
    return pd.DataFrame([(u, m, r) for u, lst in lists.items() for r, m in enumerate(lst, start=1)],
                        columns=["user_id", "merchant_id", "rank"])
