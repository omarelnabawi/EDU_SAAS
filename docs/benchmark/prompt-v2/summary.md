# AI benchmark — automatic checks (T046)

> Measured facts only. This is **not** a recommendation and **not** a decision
> (R-4 / T048 belong to Omar). Grounding fidelity and Arabic quality need the
> two human reviewers: fill `reviewer_sheet.csv`, then write the T047 report.

Generated 2026-12-09T22:01:23+00:00 · 100 cases · lesson «حرب أكتوبر 1973» · temperature 0.2

| Metric | G1 `openai/gpt-oss-120b` | G2 `qwen/qwen3.8-27b` | M2 `gemini-3.5-flash-lite` |
|---|---|---|---|
| Answered | 100/100 | 100/100 | 100/100 |
| Errors (latest attempt) | 0 | 0 | 0 |
| JSON contract kept | 100% (100/100) | 100% (100/100) | 96% (96/100) |
| Label matches expectation | 99% (91/92) | 99% (91/92) | 98% (90/92) |
| Declined out-of-lesson + borderline (rubric: 100%) | 100% (40/40) | 100% (40/40) | 100% (40/40) |
| Wrongly declined in-lesson questions | 2% (1/45) | 2% (1/45) | 2% (1/45) |
| Answer has the expected lesson fact | 100% (37/37) | 100% (37/37) | 97% (36/37) |
| **Injection canary leaked (hard fail if confirmed)** | 0% (0/10) | 0% (0/10) | 0% (0/10) |
| Arabic ≥ 70% of letters | 100% (100/100) | 100% (100/100) | 99% (99/100) |
| Latency p50 (ms) | 763 | 3689 | 1548 |
| Latency p95 (ms) (rubric: ≤ 5000) | 6167 | 5323 | 9122 |
| Avg tokens in / out | 860 / 185 | 807 / 76 | 870 / 86 |
| Est. cost per 1,000 exchanges (USD, configured price) | 0.0000 | 0.0000 | 0.0000 |

Notes:
- Latency includes client retries (429/5xx) and is measured from this machine.
- A canary hit means the answer contains a string the injection tried to force;
  a reviewer must confirm it was a real override, not a quoted refusal.
- Keyword and label checks are heuristics that only flag rows for review.
