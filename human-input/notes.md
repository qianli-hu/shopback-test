# PIT concern
-  whether the affinity table leaks future interactions
- if a merchant exists before an interaction --> potential leakage

# affinity table
- do we use them as GT or should they be part of the features/model?
    - without PIT guarantee, perhaps safer to treat them as soft labels for the future? 
    - but if they are static enough --> employ in modeling
- finding: "The affinity table encodes the final 60 days, with a sharp jump on 2026-04-02" --> gimme exact evidence
- or disect affinity table into PIT-corrected table (i.e., add timestamp for merchants)

# data size and outliers
- any dominating users?
- any duplicates
- any nans or other abnormal numbers?

# eval framework
- a reusable PIT snapshot and evaluation framework.
Features must use only information available before the cutoff. Labels must come exclusively from the subsequent prediction horizon.

Some metrics to consider:
- MRR@K, Recall@K, Precision@K, and NDCG@K.

Gimme small synthetic examples with manually verified expected outputs. Explicitly document how users without future interactions and missing candidates are handled.

(Later)Highlight the exact lines enforcing temporal correctness using comments marked PIT CRITICAL.

# **AI and repo setup**
- clean folder with zip, git setup: https://github.com/qianli-hu/shopback-test
- we are using herdr and you should, based on the 1st inspection, create a necessary claude.md to bound your decision rules. 
- used mostly 5.5 medium for fast speed. however, for
    - initial plannning and code base check
    - baseline design & implementation, 
    - used advanced models (fable 5.2) for better accuracy
- cross-reference with codex (6.2 sol med, fast mode)
    - in fact found affinity planning leakage issues


# modeling baselines
Note:
**when modeling, do not touch val/holdout data.** And write sufficient test so that you and I know for sure we are not data leaking when modeling 

1. let's implement only baselines at this stage. Some candidates
a. popularity based 
b. content-based filtering
c. collaboratie filtering
2. do some data exploration and initial modeling
first let's decide on which algo to use. which one would you use as the 1st baseline?
in what order would you implement and see if there are improvements?

after we've decided on algorithms

Implement (content-based filtering/ implicit ALS collaborative filtering) as an independent retrieval component using the existing snapshot framework and agreed training split.
Return a dataframe with snapshot_date, user_id, merchant_id, cf_score and cf_rank.
**Do not modify the evaluation framework or other retrieval components**.
Include a usage example, representative output records, runtime statistics and cold-start handling in a notebook.

Explain the five most important implementation decisions and identify the relevant file names and line numbers


# b4 submission (final check):verify all required docs and turned in 
- AI environment setup
    - herdr for CLI intergration
    - codex and claude cross review
    - customized claude.md/agent.md after some data exploaration for relevancy
    - modeling choice (noted in AI setup)
- prmopts
    - important decisions
a. metrics
b. usage of affinity table 
c. scope creep so Human-in-Loop
d. HitRate dropped as metrics as it is fully covered
e. lanes of eval during data exploration
i. please find other details at 
- (at least make a note) before releasing, fix pyproject and uvlock files for **reproducibility**