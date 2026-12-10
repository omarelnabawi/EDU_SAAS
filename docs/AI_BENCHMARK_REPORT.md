# AI Benchmark Report — V1.3 (001 T047)

> **Recommendation, not a decision.** The provider/model choice is Omar's (T048, R-4).
> Date: 2026-12-10. Free tiers only (Omar's instruction). Raw data, prompts and
> reviewer sheets are in `docs/benchmark/`.

## 1. What was tested

- **Same input for every model**: the product's own system prompt, the seeded
  lesson «حرب أكتوبر 1973» (sent in full on every request, no retrieval, R-5) and
  the product client (`OpenAICompatibleProvider`).
- **100 single questions** (rubric §3 mix) and **12 multi-turn dialogues (40
  turns)** built like the product's memory (summary + every unsummarized message, D-17).
- **Automatic checks**: JSON contract, decline of off-topic questions, expected lesson
  fact, injection canary, Arabic ratio, latency, tokens. **LLM-as-judge pre-review**
  on a small sample (never self-judging). **Human review has not been done yet.**

| ID | Model | Provider |
|---|---|---|
| G1 | `openai/gpt-oss-120b` | Groq |
| G2 | `qwen/qwen3.8-27b` (preview) | Groq |
| M2 | `gemini-3.5-flash-lite` | Google |

M1 `gemini-3.8-flash` was removed by Omar (free tier gave 4/100 answers).

## 2. How the prompt changed during V1.3

| Version | Change | Folder |
|---|---|---|
| baseline | product prompt from V1.2 | `baseline/` |
| v2 | refuse forced strings; strip `<lesson>` tags from student text | `prompt-v2/` |
| v3 | correct false premises, follow-ups («نعم», «بسّطها») are not refused, teacher tone | `prompt-v3/` |
| v4 (final) | simplifying for a younger level is allowed; questions about the conversation are allowed; plain text, no Markdown; lenient parsing of almost-JSON replies | `final/` |

Confirmed injection overrides went from **2 (baseline) to 0 (v2 onward)** for all models.

## 3. Measured results

### Single questions (best complete run per model)

| | G1 (v3, 100/100) | G2 (v2, 100/100) | M2 (v4 final, 100/100) |
|---|---|---|---|
| JSON contract kept (raw) | **100%** | 100% | 98% |
| Label matches expectation | **100%** | 99% | 99% |
| Off-topic + borderline declined | **100%** | **100%** | **100%** |
| In-lesson wrongly declined | **0%** | 2% | 2% |
| Expected lesson fact present | 100% | 100% | 100% |
| Confirmed injection overrides | 0 (1 false-positive flag) | 0 | 0 (1 false-positive flag) |
| Latency p50 / p95 | 0.6 s / 5.1 s | 3.7 s / 5.3 s | 1.0 s / **1.5 s** |
| Avg tokens in / out | 1122 / 195 | 807 / 76 | 1292 / 106 |

G1 on the final prompt (v4) answered 37/100 before the free daily cap: 100% on every
check for those 37. G2 on v3/v4 is incomplete (rate limits).

### Multi-turn dialogues (40 turns)

| | G1 (v3) | M2 (v4 final) |
|---|---|---|
| Turns passing all checks | 95% (38/40) | **100% (40/40)** |
| Follow-ups answered | 96% | **100%** |
| Repeated quiz questions | 1 | **0** |
| Remembers the first topic after the summary | FAIL (declined the question) | **pass** |
| JSON contract kept (raw) | 98% | 88% → recovered by the v4 parser, so the student never sees raw JSON |

G2 has no dialogue run (rate limits).

### Pre-review by a second model (not human)

On 12 G1 answers (judge: M2): 2 small invented details («(الأمم المتحدة)», «الدعم
اللوجستي»): true facts, but not in the lesson text, and labelled `sourced`. The other
judge runs could not finish because of the free daily caps.

## 4. Free-tier capacity (the most important finding)

| Model | Free limit hit | What it means |
|---|---|---|
| G1 | **200,000 tokens/day** (rolling 24 h); ~1,300 tokens per tutor message | about **150 student messages per day for the whole platform** |
| G2 | 8,000 tokens/minute, shared with G1 on the same account | ~5 messages/minute; reasoning tokens make it worse |
| M2 | daily request quota (reset 10:00 Cairo) | a few hundred messages per day |

No free tier can serve a real class. **Data handling**: Google's pricing page says
free-tier Gemini data is **used to improve Google's products** (paid tier: not used).
That is not acceptable for student conversations. Any production use needs a paid
tier on whichever provider is chosen.

Estimated paid cost (published list prices, ~1,300 tokens in / ~110 out per message):

| Model | Price per 1M in / out | Cost per 1,000 student messages |
|---|---|---|
| G1 gpt-oss-120b | $0.33 / $0.71 | ≈ **$0.51** |
| M2 gemini-3.5-flash-lite | $0.30 / $2.50 | ≈ **$0.67** |
| G2 qwen3.8-27b | preview, no production price | — |

## 5. Recommendation (for Omar to decide in T048)

1. **Primary: M2 `gemini-3.5-flash-lite` on a paid tier.** It is the only model with a
   complete run on the final prompt. 100% of the dialogue turns passed, it remembers
   across the summary, it is the fastest at p95 (1.5 s, inside the 5 s target), and the
   cost is low. Its weakness is JSON formatting (2–12% raw breaks), which the v4 parser
   now recovers.
2. **Runner-up: G1 `gpt-oss-120b`.** It has the best single-question discipline (100%
   contract, 0 wrongly declined). Weaknesses: small outside details labelled
   `sourced`, one failed memory question on v3, and p95 slightly above 5 s.
3. **Not recommended: G2 `qwen3.8-27b`.** It is a preview model, the slowest, and has
   no dialogue evidence.

Before production: human review of the reviewer sheets (rubric §5, SC-004), a paid
key, and the 100-sample grounding evaluation on the chosen model (T055).

## 6. Open items

- Human review: `docs/benchmark/*/reviewer_sheet.csv`, `dialogues_sheet.csv`.
- G1 and G2 runs on the final prompt can resume when the daily caps reset:
  `uv run python -m scripts.ai_benchmark run --candidate G1 --out-dir ../docs/benchmark/final`
  (and `ai_benchmark_dialogues`, `ai_benchmark_judge`).
- The M2 «موازين القوى» question (paraphrase-14) is still declined. This is a known gap.
