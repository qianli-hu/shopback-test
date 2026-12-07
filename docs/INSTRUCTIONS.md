# Take-Home Assessment: AI-Assisted ML Build — Merchant Recommendation (Machine Learning Engineer)

**Time:** 2–3 hours max  **Submit within:** 48 hours

---

#### The Task

ShopBack's discovery feed recommends **merchants** to users — surfacing the right merchant (and its cashback offer) to the right user drives orders for merchants and rewards for users. You're given 12 months of interaction history. Build a recommender that produces a **top-5 merchant list per user**.

- **Output:** for each user, a ranked list of 5 merchants.
- **Production setting:** recommendation lists are generated **ahead of the period they serve** — e.g. the list a user sees next month is computed from information available **today**. Your evaluation should reflect that setting: judge your lists against interactions that happen *after* the point at which the lists could have been generated, using only information available up to that point.

Use **any** language, libraries, or framework you prefer (Python + pandas / scikit-learn / implicit / LightFM / PyTorch — your call). A notebook or a script is both fine.

**Minimum bar — a "done" submission has:**
- A working, runnable recommender that produces top-5 lists
- An honest evaluation of how good the recommendations actually are — with a metric, a validation setup, **and a point of comparison** you can justify
- A short, clear view of what drives your recommendations and where they fail (which users or merchants get poor lists, and why)

> We are **not** running a leaderboard. A simple, well-reasoned, honestly-evaluated approach beats a sophisticated model you can't explain or trust. Spend your time on judgment, not on squeezing the last decimal.

You **must** use AI coding tools (ChatGPT, Claude, Claude Code, Cursor, Copilot, etc.) to do this. Working without AI defeats the purpose of the exercise.

---

#### The Data

Three files. Fully **synthetic** — no real users, merchants, SKUs, or ShopBack data. Treat them the way you'd treat a real data export: validate before you trust.

**`interactions.csv`** — one row per user↔merchant event (~62k rows, 12 months):

| Column | Description |
| --- | --- |
| `event_id` | Unique event identifier |
| `event_timestamp` | When the event happened (ISO datetime) |
| `user_id` | User (~2.5k distinct) |
| `merchant_id` | Merchant (~380 distinct) |
| `sku_id` | The specific SKU involved (optional context — the task is merchant-level; you may ignore it) |
| `event_type` | `click` or `order` |
| `order_amount` | Order value for orders; empty for clicks |

**`merchants.csv`** — one row per merchant:

| Column | Description |
| --- | --- |
| `merchant_id` | Merchant identifier |
| `category` | Travel / Marketplace / Electronics / Fashion / Food / Health |
| `base_cashback_rate` | The merchant's standard cashback rate |
| `launch_date` | The date the merchant went live on ShopBack |

**`user_merchant_affinity.csv`** — a user→merchant affinity export from the production feature store (top ~25 merchants per user):

| Column | Description |
| --- | --- |
| `user_id` | User |
| `merchant_id` | Merchant |
| `affinity_score` | Precomputed affinity score (higher = stronger affinity) |

---

#### What to Submit

1. **Code** — a link to a Git repo, or a zip. It must run, and you must say how to run it (a one-line command, or a notebook that executes top-to-bottom).
   - Annotating the code with the prompt that drove each major step (inline comments are fine) makes it much easier for us to follow — see point 2.
   - **Include your project-level AI setup.** If you configured your AI tools as part of the project — e.g. Claude Code skills, subagents, slash-command / prompt files, a `CLAUDE.md`, hooks or MCP servers; Cursor / Windsurf rules; GitHub Copilot instructions; custom modes or agents — **commit those files** (the `.claude/`, `.cursor/`, etc. directories) or, if they live outside the repo, describe them briefly. How you set up and operationalised your AI environment is part of what we're assessing, not an afterthought.

2. **Your prompts — the initial one *and* the critical ones.** We don't just want the opening prompt; we want the prompts that actually **steered your modelling decisions**. Include:
   - Your **initial prompt**, exactly as you first typed it.
   - The **critical prompts** at each decision point — exploring and sanity-checking the data, deciding what to do with each file, choosing your evaluation metric and validation setup, and catching or correcting anything that looked wrong. A handful is plenty — quote the ones that genuinely changed your direction, as-is (don't polish them).

   Put them wherever is easiest to review: inline comments next to the relevant code, a short `PROMPTS.md`, or woven into the write-up. Just make them easy to find.

3. **A short write-up (max ~600 words).** Answer these, and **quote the specific prompt(s)** you used wherever it's relevant:
   - **How did you frame the problem before prompting?** How did you decide on an approach, what to do with each data file, and a way to measure success?
   - **How did you evaluate recommendation quality, and against what point of comparison — why those?** What did you do to trust the numbers?
   - **What did the AI get wrong** (about the data, the modelling, or the code), **and which prompt did you use to catch and correct it?**
   - **What did you deliberately *not* delegate to the AI, and why?**
   - **What would you do differently, or do next, with more time?**

Please also keep/export the **full conversation history** with your AI tool(s) and include it (a link or a file is fine) — it's useful context for the follow-up interview, not something we grade line by line.

---

#### What We're Not Evaluating
- Whether your metric numbers are high
- Whether your code is production-perfect
- Which AI tool or model family you used

#### What We Are Evaluating
- How you **think before you prompt** — and how you frame an open-ended recommendation problem
- Whether you **validated the data and the evaluation** instead of trusting the first result
- How you **course-correct** when the AI gives you something wrong
- Whether you **understand and own** what you shipped — the data decisions, the evaluation design, the model

---

*There's no single right answer. We're looking for how you work with AI on a realistic ML problem — not for a perfect recommender. Be ready to walk us through your code and your decisions in the next round.*
