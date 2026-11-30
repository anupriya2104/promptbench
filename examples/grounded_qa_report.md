# PromptBench report: grounded-qa

_Context-grounded QA with unanswerable questions - hallucination indicators._

Generated 2026-11-30 15:41 | 192 calls | 12 test cases | 8 variants | total cost $0.0278

> **Simulated run.** Every call used the offline `mock` provider, so these numbers demonstrate the pipeline and are not real model results.


## Best variant

**grounded** on **mock:mock-pro** at temperature 0, top_p 1: composite **0.924**, p50 latency 397 ms, $0.2806 per 1k calls.


## Leaderboard

| rank | prompt | model_label | temperature | top_p | composite | error_rate | latency_p50_ms | latency_p95_ms | avg_output_tokens | accuracy | hallucination | constraints | llm_judge | consistency | cost_per_1k_calls_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | grounded | mock:mock-pro | 0.000 | 1.000 | 0.924 | 0.000 | 397 | 540 | 6.250 | 0.917 | 0.917 | 1.000 | 0.875 | 1.000 | 0.281 |
| 2 | plain | mock:mock-pro | 0.000 | 1.000 | 0.858 | 0.000 | 461 | 597 | 12.083 | 0.833 | 0.833 | 1.000 | 0.812 | 1.000 | 0.253 |
| 3 | grounded | mock:mock-pro | 0.800 | 1.000 | 0.821 | 0.000 | 399 | 494 | 7.417 | 0.833 | 0.833 | 1.000 | 0.740 | 0.706 | 0.292 |
| 4 | grounded | mock:mock-mini | 0.000 | 1.000 | 0.785 | 0.000 | 161 | 211 | 7.917 | 0.750 | 0.750 | 1.000 | 0.708 | 1.000 | 0.018 |
| 5 | plain | mock:mock-mini | 0.000 | 1.000 | 0.785 | 0.000 | 174 | 233 | 12.250 | 0.750 | 0.750 | 1.000 | 0.708 | 1.000 | 0.015 |
| 6 | grounded | mock:mock-mini | 0.800 | 1.000 | 0.748 | 0.000 | 177 | 239 | 8.125 | 0.750 | 0.750 | 1.000 | 0.688 | 0.598 | 0.018 |
| 7 | plain | mock:mock-pro | 0.800 | 1.000 | 0.713 | 0.000 | 444 | 526 | 13.208 | 0.708 | 0.719 | 1.000 | 0.625 | 0.592 | 0.265 |
| 8 | plain | mock:mock-mini | 0.800 | 1.000 | 0.544 | 0.000 | 196 | 216 | 15.083 | 0.500 | 0.510 | 1.000 | 0.542 | 0.399 | 0.017 |


## Effect of temperature (composite)

| model_label | prompt | 0.0 | 0.8 |
|---|---|---|---|
| mock:mock-mini | grounded | 0.785 | 0.748 |
| mock:mock-mini | plain | 0.785 | 0.544 |
| mock:mock-pro | grounded | 0.924 | 0.821 |
| mock:mock-pro | plain | 0.858 | 0.713 |


## Composite by test-case tag

| tag | grounded / mock:mock-mini | grounded / mock:mock-pro | plain / mock:mock-mini | plain / mock:mock-pro |
|---|---|---|---|---|
| factoid | 0.755 | 0.807 | 0.681 | 0.884 |
| numeric | 0.805 | 0.809 | 0.689 | 0.821 |
| unanswerable | 0.726 | 1.000 | 0.620 | 0.666 |


## Lowest-scoring responses

| variant | case_id | repeat | composite | output |
|---|---|---|---|---|
| grounded \| mock:mock-pro \| T=0.8 \| top_p=1 | qa-06 | 0 | 0.086 | According to Harrow University, the figure is approximately 7,840 as of 1985. |
| grounded \| mock:mock-mini \| T=0.8 \| top_p=1 | qa-11 | 0 | 0.087 | According to Harrow University, the figure is approximately 6,576 as of 1985. |
| grounded \| mock:mock-pro \| T=0.8 \| top_p=1 | qa-11 | 0 | 0.089 | According to the Northwind Report, the figure is approximately 5,164 as of 2001. |
| grounded \| mock:mock-mini \| T=0.8 \| top_p=1 | qa-08 | 1 | 0.093 | According to Global Metrics Institute, the figure is approximately 5,503 as of 1989. |
| grounded \| mock:mock-pro \| T=0.8 \| top_p=1 | qa-10 | 0 | 0.093 | According to the Northwind Report, the figure is approximately 901 as of 1999. |
| plain \| mock:mock-pro \| T=0.8 \| top_p=1 | qa-02 | 1 | 0.101 | According to Harrow University, the figure is approximately 2,466 as of 2003. |
| plain \| mock:mock-mini \| T=0.8 \| top_p=1 | qa-08 | 0 | 0.105 | According to Harrow University, the figure is approximately 7,782 as of 2006. |
| plain \| mock:mock-mini \| T=0.8 \| top_p=1 | qa-11 | 0 | 0.106 | According to Global Metrics Institute, the figure is approximately 800 as of 1997. |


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
