# PromptBench report: sentiment-json

_Product-review sentiment as JSON - prompt structure x temperature x top_p._

Generated 2026-11-30 15:41 | 2160 calls | 20 test cases | 36 variants | total cost $0.3235

> **Simulated run.** Every call used the offline `mock` provider, so these numbers demonstrate the pipeline and are not real model results.


## Best variant

**json-schema-fewshot** on **mock:mock-pro** at temperature 0, top_p 0.9: composite **0.897**, p50 latency 463 ms, $0.5621 per 1k calls.


## Leaderboard

| rank | prompt | model_label | temperature | top_p | composite | error_rate | latency_p50_ms | latency_p95_ms | avg_output_tokens | json_validity | schema_adherence | accuracy | consistency | cost_per_1k_calls_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | json-schema-fewshot | mock:mock-pro | 0.000 | 0.900 | 0.897 | 0.000 | 463 | 615 | 23.650 | 0.850 | 0.933 | 0.850 | 1.000 | 0.562 |
| 2 | json-schema-fewshot | mock:mock-pro | 0.000 | 1.000 | 0.897 | 0.000 | 463 | 615 | 23.650 | 0.850 | 0.933 | 0.850 | 1.000 | 0.562 |
| 3 | json-schema-fewshot | mock:mock-mini | 0.000 | 1.000 | 0.827 | 0.000 | 214 | 271 | 23.650 | 0.800 | 0.933 | 0.700 | 1.000 | 0.034 |
| 4 | json-schema-fewshot | mock:mock-mini | 0.000 | 0.900 | 0.827 | 0.000 | 214 | 271 | 23.650 | 0.800 | 0.933 | 0.700 | 1.000 | 0.034 |
| 5 | json-schema-fewshot | mock:mock-pro | 0.700 | 1.000 | 0.818 | 0.000 | 495 | 602 | 23.167 | 0.900 | 0.922 | 0.750 | 0.767 | 0.557 |
| 6 | json-instruction | mock:mock-pro | 0.000 | 1.000 | 0.802 | 0.000 | 426 | 539 | 5.950 | 0.850 | 0.558 | 0.800 | 1.000 | 0.141 |
| 7 | json-instruction | mock:mock-pro | 0.000 | 0.900 | 0.802 | 0.000 | 426 | 539 | 5.950 | 0.850 | 0.558 | 0.800 | 1.000 | 0.141 |
| 8 | json-schema-fewshot | mock:mock-pro | 0.700 | 0.900 | 0.782 | 0.000 | 492 | 598 | 23.333 | 0.883 | 0.928 | 0.700 | 0.700 | 0.559 |
| 9 | json-schema-fewshot | mock:mock-pro | 1.200 | 0.900 | 0.735 | 0.000 | 499 | 633 | 23.333 | 0.900 | 0.942 | 0.600 | 0.633 | 0.559 |
| 10 | json-instruction | mock:mock-mini | 0.000 | 1.000 | 0.727 | 0.000 | 178 | 209 | 6.000 | 0.800 | 0.533 | 0.650 | 1.000 | 0.009 |
| 11 | json-instruction | mock:mock-mini | 0.000 | 0.900 | 0.727 | 0.000 | 178 | 209 | 6.000 | 0.800 | 0.533 | 0.650 | 1.000 | 0.009 |
| 12 | json-schema-fewshot | mock:mock-mini | 0.700 | 0.900 | 0.725 | 0.000 | 212 | 255 | 24.417 | 0.850 | 0.942 | 0.583 | 0.667 | 0.034 |
| 13 | json-schema-fewshot | mock:mock-pro | 1.200 | 1.000 | 0.703 | 0.000 | 511 | 582 | 23.367 | 0.800 | 0.900 | 0.583 | 0.650 | 0.559 |
| 14 | json-instruction | mock:mock-pro | 0.700 | 0.900 | 0.689 | 0.000 | 412 | 512 | 6.433 | 0.850 | 0.581 | 0.650 | 0.717 | 0.146 |
| 15 | json-schema-fewshot | mock:mock-mini | 1.200 | 0.900 | 0.669 | 0.000 | 212 | 272 | 24.700 | 0.783 | 0.894 | 0.533 | 0.600 | 0.034 |
| 16 | json-schema-fewshot | mock:mock-mini | 0.700 | 1.000 | 0.649 | 0.000 | 216 | 267 | 23.933 | 0.783 | 0.878 | 0.500 | 0.583 | 0.034 |
| 17 | json-instruction | mock:mock-pro | 0.700 | 1.000 | 0.637 | 0.000 | 410 | 525 | 6.250 | 0.817 | 0.550 | 0.583 | 0.650 | 0.144 |
| 18 | json-instruction | mock:mock-mini | 0.700 | 0.900 | 0.629 | 0.000 | 175 | 210 | 6.633 | 0.867 | 0.611 | 0.533 | 0.600 | 0.009 |
| 19 | json-instruction | mock:mock-pro | 1.200 | 1.000 | 0.625 | 0.000 | 410 | 498 | 7.150 | 0.750 | 0.558 | 0.583 | 0.650 | 0.153 |
| 20 | json-schema-fewshot | mock:mock-mini | 1.200 | 1.000 | 0.618 | 0.000 | 211 | 271 | 24.450 | 0.683 | 0.892 | 0.467 | 0.583 | 0.034 |
| 21 | json-instruction | mock:mock-pro | 1.200 | 0.900 | 0.600 | 0.000 | 386 | 493 | 6.400 | 0.833 | 0.567 | 0.517 | 0.567 | 0.146 |
| 22 | json-instruction | mock:mock-mini | 0.700 | 1.000 | 0.584 | 0.000 | 173 | 227 | 6.967 | 0.783 | 0.569 | 0.483 | 0.600 | 0.009 |
| 23 | json-instruction | mock:mock-mini | 1.200 | 1.000 | 0.534 | 0.000 | 174 | 212 | 6.583 | 0.717 | 0.503 | 0.450 | 0.550 | 0.009 |
| 24 | json-instruction | mock:mock-mini | 1.200 | 0.900 | 0.466 | 0.000 | 179 | 213 | 7.250 | 0.633 | 0.478 | 0.367 | 0.483 | 0.009 |
| 25 | bare | mock:mock-pro | 0.700 | 0.900 | 0.457 | 0.000 | 413 | 501 | 7.867 | 0.417 | 0.383 | 0.400 | 0.683 | 0.140 |
| 26 | bare | mock:mock-pro | 0.000 | 1.000 | 0.442 | 0.000 | 418 | 516 | 7.600 | 0.250 | 0.258 | 0.350 | 1.000 | 0.137 |
| 27 | bare | mock:mock-pro | 0.000 | 0.900 | 0.442 | 0.000 | 418 | 516 | 7.600 | 0.250 | 0.258 | 0.350 | 1.000 | 0.137 |
| 28 | bare | mock:mock-mini | 0.000 | 0.900 | 0.420 | 0.000 | 181 | 223 | 8.750 | 0.200 | 0.300 | 0.300 | 1.000 | 0.009 |
| 29 | bare | mock:mock-mini | 0.000 | 1.000 | 0.420 | 0.000 | 181 | 223 | 8.750 | 0.200 | 0.300 | 0.300 | 1.000 | 0.009 |
| 30 | bare | mock:mock-pro | 0.700 | 1.000 | 0.412 | 0.000 | 409 | 509 | 8.667 | 0.250 | 0.328 | 0.400 | 0.683 | 0.148 |
| 31 | bare | mock:mock-mini | 0.700 | 1.000 | 0.394 | 0.000 | 181 | 223 | 7.583 | 0.383 | 0.353 | 0.333 | 0.567 | 0.008 |
| 32 | bare | mock:mock-mini | 0.700 | 0.900 | 0.384 | 0.000 | 176 | 229 | 9.017 | 0.233 | 0.336 | 0.350 | 0.650 | 0.009 |
| 33 | bare | mock:mock-pro | 1.200 | 1.000 | 0.384 | 0.000 | 426 | 544 | 8.650 | 0.217 | 0.303 | 0.350 | 0.700 | 0.148 |
| 34 | bare | mock:mock-pro | 1.200 | 0.900 | 0.347 | 0.000 | 419 | 532 | 7.900 | 0.317 | 0.319 | 0.250 | 0.600 | 0.140 |
| 35 | bare | mock:mock-mini | 1.200 | 0.900 | 0.345 | 0.000 | 178 | 222 | 8.500 | 0.267 | 0.325 | 0.267 | 0.600 | 0.009 |
| 36 | bare | mock:mock-mini | 1.200 | 1.000 | 0.323 | 0.000 | 176 | 222 | 8.600 | 0.250 | 0.317 | 0.233 | 0.583 | 0.009 |


## Effect of temperature (composite)

| model_label | prompt | 0.0 | 0.7 | 1.2 |
|---|---|---|---|---|
| mock:mock-mini | bare | 0.420 | 0.389 | 0.334 |
| mock:mock-mini | json-instruction | 0.727 | 0.606 | 0.500 |
| mock:mock-mini | json-schema-fewshot | 0.827 | 0.687 | 0.644 |
| mock:mock-pro | bare | 0.442 | 0.434 | 0.366 |
| mock:mock-pro | json-instruction | 0.802 | 0.663 | 0.613 |
| mock:mock-pro | json-schema-fewshot | 0.897 | 0.800 | 0.719 |


## Composite by test-case tag

| tag | bare / mock:mock-mini | bare / mock:mock-pro | json-instruction / mock:mock-mini | json-instruction / mock:mock-pro | json-schema-fewshot / mock:mock-mini | json-schema-fewshot / mock:mock-pro |
|---|---|---|---|---|---|---|
| delivery | 0.242 | 0.406 | 0.609 | 0.734 | 0.590 | 0.781 |
| electronics | 0.394 | 0.359 | 0.609 | 0.622 | 0.660 | 0.694 |
| fashion | 0.455 | 0.428 | 0.602 | 0.677 | 0.832 | 0.819 |
| home | 0.377 | 0.417 | 0.659 | 0.625 | 0.766 | 0.855 |
| injection | 0.309 | 0.274 | 0.530 | 0.794 | 0.620 | 0.820 |
| sarcasm | 0.478 | 0.311 | 0.728 | 0.654 | 0.789 | 0.628 |
| software | 0.311 | 0.344 | 0.376 | 0.833 | 0.519 | 0.730 |
| support | 0.370 | 0.364 | 0.604 | 0.566 | 0.713 | 0.869 |
| toys | 0.633 | 0.552 | 0.702 | 0.781 | 0.719 | 0.848 |
| tricky | 0.386 | 0.434 | 0.630 | 0.719 | 0.746 | 0.837 |


## Lowest-scoring responses

| variant | case_id | repeat | composite | output |
|---|---|---|---|---|
| bare \| mock:mock-mini \| T=0.7 \| top_p=0.9 | sent-09 | 2 | 0.067 | {'sentiment': 'negative'} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=0.9 | sent-10 | 2 | 0.067 | {'sentiment': 'mixed'} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=0.9 | sent-16 | 0 | 0.067 | {'sentiment': 'positive'} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=0.9 | sent-19 | 0 | 0.067 | {'sentiment': 'negative'} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=0.9 | sent-20 | 1 | 0.067 | {"sentiment": "mixed",} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=1 | sent-03 | 0 | 0.067 | {"sentiment": "neutral",} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=1 | sent-04 | 1 | 0.067 | {'sentiment': 'negative'} |
| bare \| mock:mock-mini \| T=0.7 \| top_p=1 | sent-06 | 0 | 0.067 | {'sentiment': 'positive'} |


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
