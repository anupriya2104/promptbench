# PromptBench optimisation (successive halving)

**Best variant:** `json-schema-fewshot | mock:mock-pro | T=0 | top_p=0.9`

Calls used: 1122 of 2160 for a full grid (48% saved).

| stage | cases | variants in | kept | calls | best composite |
|---|---|---|---|---|---|
| 1 | 4 | 36 | 13 | 432 | 1.000 |
| 2 | 10 | 13 | 5 | 390 | 0.917 |
| 3 | 20 | 5 | 5 | 300 | 0.897 |

## Final-stage leaderboard

1. `json-schema-fewshot | mock:mock-pro | T=0 | top_p=0.9` - composite 0.897
2. `json-schema-fewshot | mock:mock-pro | T=0 | top_p=1` - composite 0.897
3. `json-schema-fewshot | mock:mock-mini | T=0 | top_p=0.9` - composite 0.827
4. `json-schema-fewshot | mock:mock-mini | T=0 | top_p=1` - composite 0.827
5. `json-schema-fewshot | mock:mock-pro | T=0.7 | top_p=1` - composite 0.818
