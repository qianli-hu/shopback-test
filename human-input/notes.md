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

# **AI setup**
- we are using herdr and you should, based on the 1st inspection, create a necessary claude.md to bound your decision rules. 
- used mostly 5.5 medium for fast speed. however, for
    - initial plannning and code base check
    - baseline design & implementation, 
    - used advanced models (fable 5.2) for better accuracy
- cross-reference with codex (6.2 sol med, fast mode)
    - in fact found affinity planning leakage issues


# modeling baselines

1. let's implement only baselines at this stage. 
a. popularity based
b. content-based filtering
c. collaboratie filtering




# b4 submission (final check)
- verify all required docs and turned in 
- AI environment setup
    - herdr
    - codex and claude cross review
    - reason for short customized claude.md/agent.md --> I feel with the advancement of AI, claude & agent.md should be kept brief.
