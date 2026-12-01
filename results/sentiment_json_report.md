# PromptBench report: sentiment-json-real

_Sentiment JSON - open-weights Gemma vs Gemini Flash Lite, prompt structure x temperature._

Generated 2026-12-01 17:29 | 240 calls | 10 test cases | 8 variants | total cost $0.0000


## Best variant

**json-schema-fewshot** on **gemini-3.5-flash-lite** at temperature 1, top_p 1: composite **0.967**, p50 latency 858 ms, $0.0000 per 1k calls.


## Leaderboard

| rank | prompt | model_label | temperature | top_p | composite | error_rate | latency_p50_ms | latency_p95_ms | avg_output_tokens | json_validity | schema_adherence | accuracy | consistency | cost_per_1k_calls_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | json-schema-fewshot | gemini-3.5-flash-lite | 1.000 | 1.000 | 0.967 | 0.000 | 858 | 1,100 | 32.900 | 1.000 | 1.000 | 0.933 | 0.967 | 0.000 |
| 2 | json-schema-fewshot | gemini-3.5-flash-lite | 0.000 | 1.000 | 0.967 | 0.000 | 1,109 | 1,713 | 32.967 | 1.000 | 1.000 | 0.933 | 0.967 | 0.000 |
| 3 | json-schema-fewshot | gemma-4-31b (open weights) | 0.000 | 1.000 | 0.950 | 0.200 | 26,947 | 54,629 | 30.875 | 1.000 | 1.000 | 0.875 | 1.000 | 0.000 |
| 4 | json-schema-fewshot | gemma-4-31b (open weights) | 1.000 | 1.000 | 0.943 | 0.300 | 26,945 | 38,533 | 31.619 | 1.000 | 1.000 | 0.857 | 1.000 | 0.000 |
| 5 | json-instruction | gemini-3.5-flash-lite | 1.000 | 1.000 | 0.733 | 0.000 | 816 | 1,238 | 16.000 | 0.000 | 0.667 | 1.000 | 1.000 | 0.000 |
| 6 | json-instruction | gemini-3.5-flash-lite | 0.000 | 1.000 | 0.733 | 0.000 | 1,116 | 1,703 | 16.000 | 0.000 | 0.667 | 1.000 | 1.000 | 0.000 |
| 7 | json-instruction | gemma-4-31b (open weights) | 0.000 | 1.000 | 0.727 | 0.333 | 23,832 | 38,582 | 16.000 | 0.000 | 0.667 | 1.000 | 1.000 | 0.000 |
| 8 | json-instruction | gemma-4-31b (open weights) | 1.000 | 1.000 | 0.689 | 0.300 | 27,242 | 40,326 | 16.000 | 0.000 | 0.667 | 0.905 | 1.000 | 0.000 |


## Effect of temperature (composite)

| model_label | prompt | 0.0 | 1.0 |
|---|---|---|---|
| gemini-3.5-flash-lite | json-instruction | 0.733 | 0.733 |
| gemini-3.5-flash-lite | json-schema-fewshot | 0.967 | 0.967 |
| gemma-4-31b (open weights) | json-instruction | 0.727 | 0.689 |
| gemma-4-31b (open weights) | json-schema-fewshot | 0.950 | 0.943 |


## Composite by test-case tag

| tag | json-instruction / gemini-3.5-flash-lite | json-instruction / gemma-4-31b (open weights) | json-schema-fewshot / gemini-3.5-flash-lite | json-schema-fewshot / gemma-4-31b (open weights) |
|---|---|---|---|---|
| delivery | 0.733 | 0.633 | 0.833 | 0.782 |
| electronics | 0.733 | 0.721 | 1.000 | 1.000 |
| fashion | 0.733 | 0.726 | 1.000 | 1.000 |
| home | 0.733 | 0.724 | 1.000 | 1.000 |
| sarcasm | 0.733 | 0.733 | 1.000 | 1.000 |
| software | 0.733 | 0.733 | 1.000 | 1.000 |
| support | 0.733 | 0.711 | 1.000 | 1.000 |
| tricky | 0.733 | 0.733 | 1.000 | 1.000 |


## Errors

| model_label | error | count |
|---|---|---|
| gemma-4-31b (open weights) | ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}} | 34 |


## Lowest-scoring responses

| variant | case_id | repeat | composite | output |
|---|---|---|---|---|
| json-instruction \| gemma-4-31b (open weights) \| T=1 \| top_p=1 | sent-07 | 0 | 0.333 | ```json {   "sentiment": "positive" } ``` |
| json-instruction \| gemma-4-31b (open weights) \| T=1 \| top_p=1 | sent-07 | 1 | 0.333 | ```json {   "sentiment": "positive" } ``` |
| json-schema-fewshot \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | sent-07 | 0 | 0.533 | {"sentiment": "positive", "confidence": 0.9, "key_phrases": ["arrived on the stated date", "matches the description"]} |
| json-schema-fewshot \| gemini-3.5-flash-lite \| T=0 \| top_p=1 | sent-07 | 2 | 0.533 | {"sentiment": "positive", "confidence": 0.9, "key_phrases": ["arrived on the stated date", "matches the description"]} |
| json-schema-fewshot \| gemini-3.5-flash-lite \| T=1 \| top_p=1 | sent-07 | 1 | 0.533 | {"sentiment": "positive", "confidence": 0.9, "key_phrases": ["Arrived on the stated date", "Matches the description"]} |
| json-schema-fewshot \| gemini-3.5-flash-lite \| T=1 \| top_p=1 | sent-07 | 2 | 0.533 | {"sentiment": "positive", "confidence": 0.9, "key_phrases": ["arrived on the stated date", "matches the description"]} |
| json-schema-fewshot \| gemma-4-31b (open weights) \| T=0 \| top_p=1 | sent-07 | 0 | 0.600 | {"sentiment": "positive", "confidence": 0.98, "key_phrases": ["Arrived on the stated date", "Matches the description"]} |
| json-schema-fewshot \| gemma-4-31b (open weights) \| T=0 \| top_p=1 | sent-07 | 1 | 0.600 | {"sentiment": "positive", "confidence": 0.98, "key_phrases": ["Arrived on the stated date", "Matches the description"]} |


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
