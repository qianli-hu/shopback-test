# Checklist 2 — Questions for me to answer (later)

Two kinds: **(A) decisions I need to make** before the build continues, and **(B) the write-up questions** I must answer in my own words. Draft notes go under each item.

## A. Decisions (settled ones are mirrored in `docs/decisions.md`)

- [x] **A1. Affinity table excluded from every backtest** → D5 (P03/P04)
- [ ] **A2. Affinity in production:** raw export in the June lists, or only the recovered PIT recipe (roadmap step 5)?
- [x] **A3. Horizon = 1 calendar month** → D1
- [x] **A4. Hit definition** (replaces "target"): headline (a) any interaction + (b1) order + GMV-capture@K? → D8: (a) + (b1) only (P06)
- [x] **A5. Split = train Jan/Feb/Mar · val Apr · test May** → D6 (C1)
- [x] **A6. Launch dates known in advance** → D2 (P04: "assume it known")
- [x] **A7. Repeats allowed, measured, revisit later** → D3 (P04)
- [x] **A8. Baselines:** popularity first (+ repeat as a reference), then CBF → CF → hybrid → C3
- [x] **A9. Headline Recall@5**, plus other metrics / K / strata → D4
- [x] **A10. Scope:** model ladder up to RRF + LambdaRank hybrid → C3
- [x] **A11. Val/test option:** Option 1 (Apr/May) default vs Option 2 (Mar / Apr+May). → D10: Option 1 (P06)
- [x] **A12. Segment definitions** loosened → D12 (P06). Was: (whale ≥ p90 90-day GMV, minnow < buyer median, stringent = orders < 20% of events; spec §6)

## B. Write-up questions (answer in my own words; quote prompts)

- [ ] **B1. How did I frame the problem before prompting?** How did I decide on the approach, what to do with each file, and how to measure success?
  - Notes: ...
- [ ] **B2. How did I evaluate quality, against what point of comparison, and why those? What did I do to trust the numbers?**
  - Notes: ...
- [ ] **B3. What did the AI get wrong (data / modelling / code), and which prompt caught and corrected it?**
  - Candidates so far: (to fill as they happen; e.g. any EDA claim I overturn, any leak or bug I catch)
- [ ] **B4. What did I deliberately *not* delegate to the AI, and why?**
  - Candidates: the decision to drop the affinity table; the horizon/split choice; the metric choice; judging whether results are plausible.
- [ ] **B5. What would I do differently / next with more time?**
  - Candidates: point-in-time affinity snapshots; cold-start merchant strategy (category × cashback priors); online A/B design; re-ranking for exposure of new merchants.

## C. Interview prep (things they may probe)
- [ ] Why is the affinity table leaky? Can I explain the 2026-04-02 step and the hit-rate jump from memory?
- [ ] Why does a popularity baseline matter so much here (top-5 stable all year)?
- [ ] What fraction of May demand is structurally unreachable for a history-only model (~20% on new merchants)?
- [ ] How would this change at 10× / 1000× scale?
