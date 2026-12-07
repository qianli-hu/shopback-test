1. **How did you frame the problem before prompting?** How did you decide on an approach, what to do with each data file, and a way to measure success?
- through a combination of EDA, data poking, and interaction with AI
- what to do with each file:
    1. user file: content-based filtering, collaborative filtering
    2. merchant file: content-based filtering as well as CF and popularity filtering, and later hybrid
    3. affinity file: **not PIT** as suggested by evidence
        - hold until more info confirmed
        - future step: build a PIT affinity file for future usage

- success measurement: eval framework grows with EDA and training progress: 
    a. first we consider all hits
    b. then a separate lane as "repeat" dominates
    c. then a blended metric system to consider both

2. **What did the AI get wrong**
- please see the dedicated correction .md : /projects/shopback/docs/corrections.md, which is kept as traces for decision process
- An AI summary for this doc

3. **What did you deliberately *not* delegate to the AI, and why?**
- decision makings:
    a. modeling choice for baseline: it is crucial to define the success criteria. Namely, should we consider heavily the repeated merchants as successes? Finally, I made the decision "yes", with discounted weight (compared to new discoveries)
    b. which models to use for coding/exploratory tasks/planning/reviewing
    c. which metrics as the main metric to direct given current dataset
    (in other words --> focus on the output, drive thru and grill thru the necessary starting questions)
    d. from train/val split to train/val/test(final holdout) split to simulate real-world production scenario
    e.  the exploration slot goes in so new merchants **get exposure and generate data for later iterations.** 
- data exploration
    - asked for notebook so I can inspect and run the cells
- model running before shipping
    - need to make sure the model works and can produce results
- core function inspection
- test run
    - take control to inspect all cases passes and necessary tests are covered

4. **What would you do differently, or do next, with more time?**
- notes are in future works. Some notable mentions:
1. Distribution-matched validation
2. better handling of the cold-start problem
3. Better utilisation of the affinity set
4. More advanced modeling: 
    - lightgbm (lambdaMark), GRU4REC as stronger baselines
    - better params search (for example, ALS now is untuned)
    - ensembling between current models & lightgbm as reranker
    - **LLM-based recommendation**:
        - for example, Jev with canonical checks and harness for hallunication/grammar checks
    - however, note that at such small data scale, the algorithms might overfit.

5. **weakness of model**
1. might overfit as datasize not large
2. do not consistently beat other baseline candidates
3. has to adjust to new merchants **using validation data,** as before april, not many new merchants exists. ==> thought process
    - we need trn/val/test split 
    - yet the trn datas finding suggest that: a. popularity and previous history of users might dominate and b. we do not have many new users in the trn months and c. common content-based filtering won't deal with this problem. 
    - for release, **we need a rule that works,** so I spent time search for a rule that works and 
4. do not handle distribution drift in the dataset well
