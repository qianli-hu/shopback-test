# Codex review: impl_v0.6

_Model: `gpt-6.2-sol` · reasoning effort: `medium` · tier: `priority` · 2026-12-07T01:27Z · prompt: `docs/reviews/codex_impl_review_prompt.md`_

- **[CRITICAL] D11 access bypass** → [data.py:107](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/data.py:107) → [VERIFIED] A direct loader call can supply the public `"runner"` token. The legacy EDA unlock independently bypasses the test lock and loads banned affinity. Train-mode parsing also infers dtypes before filtering, so a frozen row can change the dtype of visible rows. Remove legacy access, confine held-out loading to the runner, and filter using an explicit timestamp schema before converting other fields.

- **[CRITICAL] Snapshot carries future metadata** → [snapshot.py:73](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/snapshot.py:73) → [VERIFIED] A future-only SKU survives in filtered history’s categorical vocabulary. Project both tables onto explicit model-visible schemas and strip inherited metadata. Perturb and compare the entire snapshot.

- **[CRITICAL] Paired CI can compare different outcomes** → [evaluate.py:110](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:110), [evaluate.py:219](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:219) → [VERIFIED] Identical lists produced a Recall@5 delta of `0.25` after changing one synthetic label with the same cutoff and users. Bind snapshots, truth, recommendations, and reports to dataset and fold provenance. Require matching outcome fingerprints and unique pairing keys.

- **[CRITICAL] Model mutation changes evaluation inputs** → [runner.py:42](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/runner.py:42) → [VERIFIED] In-place history edits during fitting changed repeat-slot share for identical lists. Give models isolated snapshots and retain evaluator-owned inputs.

- **[MAJOR] PIT tests miss supervised and cache regressions** → [pit.py:23](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/pit.py:23), [test_snapshot.py:71](/Users/qianlihu/Documents/projects/shopback/tests/test_snapshot.py:71) → [VERIFIED] The harness passes raw data to optional-argument factories that the runner calls with no arguments. A warmed cache can mask leakage, and the origin test never exercises supervised fitting. Match factory calls, isolate caches, and use a supervised runner spy to verify delivered origins, label ends, and candidate rules. Exercise the generic external `as_of` equality guard with an allowed synthetic table.

- **[MAJOR] Reporting edge cases block reliable baseline runs** → [evaluate.py:143](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:143), [runner.py:62](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/runner.py:62) → [VERIFIED] Empty truth crashes headline generation. Duplicate `ks` inflate user support. A failed test run can consume the one-shot lock before any report exists. Preserve the empty summary schema, validate unique positive integer Ks before loading, and distinguish preflight failures from held-out exposure.

- **[MINOR] Scored lists can violate tie policy** → [evaluate.py:38](/Users/qianlihu/Documents/projects/shopback/src/shopback_rec/evaluate.py:38) → [VERIFIED] Finite tied scores pass with arbitrary merchant order. Check supplied scores against descending score and ascending merchant ID.

52 synthetic tests passed. The write-dependent suite and smoke run were skipped under the read-only constraint.

VERDICT: CRITICAL-FOUND