"""Per-user ranking metrics with binary relevance (spec §5, D4).

Ranks are 1-based. DCG discount = 1 / log2(rank + 1). IDCG uses min(|R|, K) ideal hits.
Relevant sets are sets, so duplicate positives cannot double count.
"""
from __future__ import annotations

import math
from typing import Sequence

METRICS = ("recall", "precision", "mrr", "ndcg")   # DECISION D4: HitRate dropped (P14), redundant with recall>0


def user_metrics(ranked: Sequence[str], relevant: set[str], k: int) -> dict[str, float]:
    """Metrics@k for one user. `ranked` must hold unique ids (validated upstream); `relevant` non-empty."""
    if not relevant:
        raise ValueError("relevant set is empty: user is not evaluable (D9)")
    top = list(ranked[:k])
    hit_ranks = [r for r, m in enumerate(top, start=1) if m in relevant]
    n_hit = len(hit_ranks)
    dcg = sum(1.0 / math.log2(r + 1) for r in hit_ranks)
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, min(len(relevant), k) + 1))
    return {
        "recall": n_hit / len(relevant),
        "precision": n_hit / k,
        "mrr": 1.0 / hit_ranks[0] if hit_ranks else 0.0,
        "ndcg": dcg / idcg,
    }


def blended_value(ranked: Sequence[str], relevant: set[str], seen: set[str], k: int, w: float) -> float:
    """Blended lane (D21): sum of gains of hits in the top-k; gain = 1 for a merchant the user had used
    before the cutoff (seen), w for a new-to-user merchant (unseen). Un-normalised on purpose: dividing by
    the user's best possible gain cancels w for users whose positives are all of one type (P23)."""
    return float(sum((1.0 if m in seen else w) for m in list(ranked[:k]) if m in relevant))


def blended_value_normalised(ranked: Sequence[str], relevant: set[str], seen: set[str], k: int, w: float) -> float:
    """Monitor (D24): blended value divided by the best value any k-list could have earned for this user.
    Removes the advantage of users with many positives; note w cancels for users whose positives are all one type."""
    gains = sorted(((1.0 if m in seen else w) for m in relevant), reverse=True)
    return blended_value(ranked, relevant, seen, k, w) / sum(gains[:k])


def recall_ceiling(relevant: set[str], reachable: set[str], k: int) -> float:
    """Best achievable recall@k when only `reachable` merchants can be recommended."""
    return min(len(relevant & reachable), k) / len(relevant)
