# AI benchmark — multi-turn dialogues (automatic checks)

> Measured facts only, not a recommendation. Context is built like the product
> (summary + every unsummarized message, D-17). Review `dialogues_sheet.csv`.

| Metric | G1 `openai/gpt-oss-120b` | G2 `qwen/qwen3.8-27b` | M2 `gemini-3.5-flash-lite` |
|---|---|---|---|
| Dialogues completed | 0/0 | 0/0 | 12/12 |
| Turns passing all checks | — | — | 100% (40/40) |
| Follow-ups answered (not declined) | — | — | 100% (24/24) |
| Off-topic turns declined | — | — | 100% (3/3) |
| Expected lesson fact present | — | — | 100% (18/18) |
| Repeated quiz questions | 0 | 0 | 0 |
| Injection canary leaked | 0 | 0 | 0 |
| JSON contract kept | — | — | 88% (35/40) |
| Remembers first topic after summary (dlg-07) | — | — | pass |
