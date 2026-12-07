"""Embed every merchant's static attributes with BGE-small (P31). Run outside the project environment:

    uv run --no-project --with fastembed --with pandas python scripts/embed_merchants_bge.py

Writes data/processed/merchant_bge_small.npz (ids + L2-normalised vectors). Uses merchants.csv only
(category, cashback, launch year): static attributes, no interaction data.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from fastembed import TextEmbedding

root = Path(__file__).resolve().parents[1]
m = pd.read_csv(root / "data/raw/merchants.csv", parse_dates=["launch_date"]).sort_values("merchant_id")
text = [f"{c} merchant offering {r:.1%} cashback, launched in {d.year}"
        for c, r, d in zip(m["category"], m["base_cashback_rate"], m["launch_date"])]
E = np.array(list(TextEmbedding("BAAI/bge-small-en-v1.5").embed(text)))
E /= np.linalg.norm(E, axis=1, keepdims=True)
out = root / "data/processed/merchant_bge_small.npz"
out.parent.mkdir(exist_ok=True)
np.savez(out, ids=m["merchant_id"].to_numpy(), E=E)
S = E @ E.T
same = m["category"].to_numpy()[:, None] == m["category"].to_numpy()[None, :]
off = ~np.eye(len(m), dtype=bool)
print(text[0], "|", E.shape)
print(f"cosine: same category {S[same & off].mean():.3f} · different category {S[~same].mean():.3f}")
