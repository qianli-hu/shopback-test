"""Spec §5 worked example. Expected values computed by hand; Codex review M-2 asked for both aggregates."""
import math

import pytest

from shopback_rec.metrics import recall_ceiling, user_metrics

L = list("ABCDE")
CASES = {
    "u1": ({"B", "F"}, dict(recall=0.5, precision=0.2, mrr=0.5, ndcg=0.3869)),
    "u2": ({"A", "C", "E"}, dict(recall=1.0, precision=0.6, mrr=1.0, ndcg=0.8855)),
    "u3": ({"G"}, dict(recall=0.0, precision=0.0, mrr=0.0, ndcg=0.0)),
    "u5": (set("ABCDEXY"), dict(recall=0.7143, precision=1.0, mrr=1.0, ndcg=1.0)),
}


@pytest.mark.parametrize("user", CASES)
def test_worked_example_per_user(user):
    relevant, expected = CASES[user]
    got = user_metrics(L, relevant, k=5)
    for metric, value in expected.items():
        assert got[metric] == pytest.approx(value, abs=1e-4), metric


@pytest.mark.parametrize("users, expected", [
    (("u1", "u2", "u3"), dict(recall=0.5, precision=0.2667, mrr=0.5, ndcg=0.4241)),
    (("u1", "u2", "u3", "u5"), dict(recall=0.5536, precision=0.45, mrr=0.625, ndcg=0.5681)),
])
def test_worked_example_aggregates(users, expected):
    per_user = [user_metrics(L, CASES[u][0], k=5) for u in users]
    for metric, value in expected.items():
        assert sum(p[metric] for p in per_user) / len(per_user) == pytest.approx(value, abs=1e-4), metric


def test_dcg_discount_is_one_over_log2_rank_plus_one():
    # single relevant item at rank 3 -> DCG = 1/log2(4) = 0.5; IDCG = 1
    assert user_metrics(L, {"C"}, k=5)["ndcg"] == pytest.approx(1 / math.log2(4))


def test_user_without_positives_is_not_evaluable():  # D9
    with pytest.raises(ValueError):
        user_metrics(L, set(), k=5)


def test_recall_ceiling():
    assert recall_ceiling({"A", "B"}, reachable={"A"}, k=5) == 0.5
    assert recall_ceiling(set("ABCDEFG"), reachable=set("ABCDEFG"), k=5) == pytest.approx(5 / 7)


def test_blended_value_hand_example():  # D21: seen hit = 1, unseen hit = w, un-normalised
    from shopback_rec.metrics import blended_value
    # list A..E; positives B (seen), C (unseen), F (unseen, not in list) -> hits B and C
    assert blended_value(L, {"B", "C", "F"}, seen={"B"}, k=5, w=3) == 4.0
    assert blended_value(L, {"B", "C", "F"}, seen={"B"}, k=5, w=1) == 2.0
    assert blended_value(L, {"B", "C", "F"}, seen={"B"}, k=2, w=3) == 1.0     # C is at rank 3
    assert blended_value(L, {"G"}, seen=set(), k=5, w=3) == 0.0


def test_blended_value_normalised_hand_example():  # D24 monitor
    from shopback_rec.metrics import blended_value_normalised
    # positives B (seen, 1), C (unseen, 3), F (unseen, 3; not listed): got 4 of a best possible 7
    assert blended_value_normalised(L, {"B", "C", "F"}, seen={"B"}, k=5, w=3) == pytest.approx(4 / 7)
    assert blended_value_normalised(L, {"B"}, seen={"B"}, k=5, w=3) == 1.0          # w cancels: single-type user
