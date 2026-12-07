Note: revised after submission, as I ran out of time for a final commit.

1. **How did you frame the problem before prompting?** How did you decide on an approach, what to do with each data file, and a way to measure success?
- through a combination of EDA, data poking, and interaction with the AI
- what to do with each file:
    1. interaction file: the source for the model and the labels
    2. merchant file: used for PIT concerns
    3. affinity file: **not PIT**, as the evidence suggests
        - held out until more information is confirmed
        - future step: build a PIT affinity file for later use
- define the success measurement first; the eval framework grew with the EDA and the training progress:
    a. first we considered all hits
    b. then a separate lane, as "repeat" dominates
    c. then a blended metric to account for discoveries

2. **What did the AI get wrong?**
- please see the dedicated corrections file, `docs/corrections.md`, which is kept as a trace of the decision process (an AI summary of the corrections)

3. **What did you deliberately *not* delegate to the AI, and why?**
- decision making:
    a. the modeling choice for the baseline: it is crucial to define the success criteria. Namely, should we count repeated merchants as successes? In the end I decided on a partial "yes" but with a discounted weight (compared to new discoveries), however, the metrics should be in line with the company's overall **business goal** and Product requirement and Engineering requirement, often outlines in (PRD and later ERD)
    b. which models to use for coding / exploratory tasks / planning / reviewing
    c. which metric to use as the main metric, given the current dataset
    (in other words --> focus on the output, and drive and grill through the necessary starting questions)
    d. moving from a train/val split to a train/val/test (final holdout) split, to simulate a real-world production scenario
    e. the exploration slot, so that new merchants **get exposure and generate data for later iterations**
- data exploration
    - asked for a notebook so I could inspect and run the cells
- running the model before shipping
    - needed to make sure the model works and can produce results
- core function inspection
- test run
    - took control to check that all cases pass and the necessary tests are covered

4. **What would you do differently, or do next, with more time?**
- notes are in `docs/future_work.md`. Some notable mentions:
- distribution-matched validation
- better handling of the cold-start problem
- better utilisation of the affinity set
- more advanced modeling:
    - LightGBM (LambdaMART) and GRU4Rec as stronger baselines
    - better parameter search (for example, ALS is currently untuned)
    - ensembling the current models, with LightGBM as a reranker
    - **LLM-based recommendation**:
        - for example, Jev with canonical checks and a harness for hallucination/grammar checks
    - however, note that at such a small data scale, these algorithms might overfit

5. **Weaknesses of the model**
- might overfit, as the dataset is not large
- does not consistently beat the other baseline candidates
- had to adjust to new merchants **using validation data**, as not many new merchants exist before April. ==> thought process:
    - we need a train/val/test split
    - yet the train-data findings suggest that: a. popularity and the users' previous history might dominate, b. we do not have many new users in the train months, and c. common content-based filtering won't deal with this problem
    - for release, **we need a rule that works**, so I spent time searching for one on the validation month (this became the exploration slot)
- does not handle distribution drift in the dataset well

6. **How did you evaluate, against what, and why trust the numbers?**
- validation setup:
    - lists are built on the 1st of a month from earlier events only, and judged on that month's interactions
    - train/val/test split by cutoff: train Jan/Feb/Mar 2026, validation April (used for tuning and added a rule-based part into the algorithm to salvage new merchant surfacing problems), test May (run once, at the end)
- metrics:
    - main metric (the gate): **value@5**. Each listed merchant the user engages with scores 1 point if the user already knew it, and 3 points if it is new to the user. The score is averaged over the users active in that month
    - why: repeat merchants dominate the hits, so plain recall mostly rewards repeats. The 3x weight is my judgement of what a new discovery is worth
    - monitors: Recall@5, Precision@5, MRR@5 and NDCG@5, for any interaction and for orders only; recall on new-to-user merchants and on merchants with no history; zero-hit users; coverage; activity and value segments
    - HitRate was dropped, as it is fully covered by recall and MRR
- points of comparison, and why:
    - popularity: the standard non-personalised bar
    - pure repeat model: the strongest simple rule in this data (55-60% of monthly user-merchant pairs are repeats)
    - also collaborative filtering (ALS, untuned) and content-based filtering (on validation)
- results on the test month (May 2026, 1,850 users):
    - shipped model: value@5 0.974, Recall@5 0.406
    - pure repeat: value@5 1.001, Recall@5 0.453
    - ALS (untuned): value@5 0.777, Recall@5 0.327
    - popularity: value@5 0.505, Recall@5 0.180
    - the shipped model clearly beats popularity and untuned ALS
    - it does **not** beat the pure repeat model: value@5 -0.027 [-0.061, +0.011] (not significant), Recall@5 -0.046. It trades recall for discovery: with the exploration slot, recall on merchants with no history goes from 0.000 to 0.205
- why trust the numbers:
    - one function builds everything a model can see at a cutoff; tests delete the future events and require identical lists; val/test sit behind a lock
    - the metrics are tested against hand-computed cases, and differences are reported with bootstrap confidence intervals
    - a Codex review and my own notebook run for confirmation
    - the metrics are consistent with the EDA findings: repeat patterns dominate the training months, which is why the repeat model is the main part of the shipped model
