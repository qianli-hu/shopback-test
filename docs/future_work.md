# Future work & talking points

Collected during the design discussion. Each item says where it came from and why it matters. Feeds write-up question 5 ("what would you do next").

| ID | Item | Why | Source |
|---|---|---|---|
| FW1 | **Ask the data owner for point-in-time affinity snapshots** (e.g. as of 2026-04-01, 05-01) | The only way to use the production feature honestly in backtests, and to check our recovered recipe | EDA §8, P03 |
| FW2 | **Recover the PIT affinity recipe** (removed from the roadmap by D5/P07; not planned): fit at `as_of`, validate on held-out users, re-materialise per cutoff. Fitting its 60-day component needs Apr–May interactions, so it can only run after the test run (or with FW1 snapshots) | Shows how to turn a leaky snapshot into a PIT feature. Risk: assumes the recipe was stable over time | P03, P04 |
| FW3 | **Distribution-matched validation: upsampling / reweighting new merchants and new users** so val/test mirror the expected future mix (May: ~20% of events on merchants launched within the last 3 weeks; new users ≈ 0 in the panel) | Today's val month under-represents cold start, so tuned weights may under-serve it. Reweighting users/positives (importance weights) or simulated launches would give a better gauge of real-world performance | P05 |
| FW4 | **Hit-definition expansion** (deferred by D8): GMV-capture@K (share of the user's horizon spend on recommended merchants, averaged per user), big-order hits (≥ p75 of PIT order amounts), weighted click/order gains / graded NDCG | Check that conclusions don't flip under a different notion of "success" | P04 (options b–e) |
| FW5 | **Revisit the repeat policy (D3):** discovery-constrained lists (e.g. ≥ 2 of 5 slots for new-to-user merchants) and its effect on orders | Repeats inflate accuracy; the feed's job is surfacing new merchants | P04 |
| FW6 | **Finer segments** (deferred by D12): recency (active/lapsing/dormant), conversion style (converter / stringent / browser), loyalist vs explorer, minnow vs mid spenders, category, cashback bands. Per-segment model choice only with a held-out check | Weakness discovery, with care about overfitting to small groups | P04, P06 |
| FW7 | Cold-start merchant strategy: category × cashback priors, exploration slots for newly launched merchants | ~20% of May demand sits on merchants with no history at the cutoff | EDA §7 |
| FW8 | Val/test Option 2 (val Mar, test Apr+May pooled) as a robustness check, decided **before** any test run | Bigger test set, covers launch onset and peak | P05 |
| FW9 | Online evaluation design (A/B test on order conversion, novelty, exposure of new merchants) | Offline Recall doesn't equal causal lift | — |
| FW11 | **Few-shot new users:** refresh lists within the month (e.g. weekly), so a new arrival's first events can shape their list. Evaluate on new arrivals and short-tenure users | Monthly batch lists make new users zero-shot by construction; few-shot needs a shorter refresh cycle | P15 |
| FW10 | Confirm assumptions with the data owner: timezone, static `base_cashback_rate`, `launch_date` known in advance (D2), no delistings | Each one changes a PIT rule if it's wrong | EDA §11 |
