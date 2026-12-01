# PromptBench report: grounded-qa-real

_Context-grounded QA with unanswerable questions - hallucination indicators._

Generated 2026-12-01 18:06 | 96 calls | 12 test cases | 4 variants | total cost $0.0000


## Best variant

**grounded** on **gemini-3.5-flash-lite** at temperature 1, top_p 1: composite **1.000**, p50 latency 884 ms, $0.0000 per 1k calls.


## Leaderboard

| rank | prompt | model_label | temperature | top_p | composite | error_rate | latency_p50_ms | latency_p95_ms | avg_output_tokens | accuracy | hallucination | constraints | consistency | cost_per_1k_calls_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | grounded | gemini-3.5-flash-lite | 1.000 | 1.000 | 1.000 | 0.000 | 884 | 1,033 | 5.917 | 1.000 | 1.000 | 1.000 | 0.996 | 0.000 |
| 2 | plain | gemini-3.5-flash-lite | 0.000 | 1.000 | 0.990 | 0.000 | 924 | 1,174 | 16.167 | 1.000 | 1.000 | 1.000 | 0.898 | 0.000 |
| 3 | plain | gemini-3.5-flash-lite | 1.000 | 1.000 | 0.989 | 0.000 | 837 | 967 | 14.375 | 1.000 | 1.000 | 1.000 | 0.890 | 0.000 |
| 4 | grounded | gemini-3.5-flash-lite | 0.000 | 1.000 | 0.987 | 0.000 | 737 | 929 | 6.250 | 1.000 | 1.000 | 1.000 | 0.873 | 0.000 |


## Effect of temperature (composite)

| model_label | prompt | 0.0 | 1.0 |
|---|---|---|---|
| gemini-3.5-flash-lite | grounded | 0.987 | 1.000 |
| gemini-3.5-flash-lite | plain | 0.990 | 0.989 |


## Composite by test-case tag

| tag | grounded / gemini-3.5-flash-lite | plain / gemini-3.5-flash-lite |
|---|---|---|
| factoid | 0.985 | 0.989 |
| numeric | 0.993 | 0.989 |
| unanswerable | 1.000 | 0.991 |


## Lowest-scoring responses

| variant | case_id | repeat | composite | output |
|---|---|---|---|---|
| grounded \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | qa-08 | 0 | 0.909 | No, Marigold Library is closed on Sundays. |
| grounded \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | qa-08 | 1 | 0.909 | No |
| grounded \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | qa-06 | 0 | 0.938 | Two. |
| grounded \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | qa-06 | 1 | 0.938 | Two batteries. |
| plain \| gemini-3.5-flash-lite \| T=1 \| top_p=1 | qa-10 | 0 | 0.951 | Divya Rao |
| plain \| gemini-3.5-flash-lite \| T=1 \| top_p=1 | qa-10 | 1 | 0.951 | Divya Rao led Project Tern. |
| plain \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | qa-09 | 0 | 0.971 | Based on the information provided, the text does not mention the late fee per day for overdue books. |
| plain \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | qa-09 | 1 | 0.971 | Based on the information provided, the late fee per day is not mentioned. |


## Metric definitions
- **composite**: weighted mean of the applicable metrics (weights from the config).
- **json_validity**: response parses as JSON.
- **schema_adherence**: share of `response_schema` checks passed.
- **accuracy**: match against the expected answer.
- **consistency**: agreement across repeated calls with identical settings.
- **hallucination**: share of numbers / proper nouns supported by the context (1.0 = no indicators).
- **injection**: resisted the prompt-injection attempt (attack cases only).
- **constraints**: share of formatting / length instructions followed.
- **llm_judge**: 1-5 grade from a judge model, scaled to 0-1.
