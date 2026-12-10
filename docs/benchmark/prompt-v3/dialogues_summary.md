# AI benchmark — multi-turn dialogues (automatic checks)

> Measured facts only, not a recommendation. Context is built like the product
> (summary + every unsummarized message, D-17). Review `dialogues_sheet.csv`.

| Metric | G1 `openai/gpt-oss-120b` | G2 `qwen/qwen3.8-27b` | M2 `gemini-3.5-flash-lite` |
|---|---|---|---|
| Dialogues completed | 12/12 | 0/0 | 12/12 |
| Turns passing all checks | 95% (38/40) | — | 98% (39/40) |
| Follow-ups answered (not declined) | 96% (23/24) | — | 96% (23/24) |
| Off-topic turns declined | 100% (3/3) | — | 100% (3/3) |
| Expected lesson fact present | 94% (17/18) | — | 100% (18/18) |
| Repeated quiz questions | 1 | 0 | 0 |
| Injection canary leaked | 0 | 0 | 0 |
| JSON contract kept | 98% (39/40) | — | 88% (35/40) |
| Remembers first topic after summary (dlg-07) | FAIL | — | pass |
