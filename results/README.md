# Real-model results

Reports from real Gemini API runs (free tier, December 2026), summarised in the main README under **Key findings**.

| File | Experiment |
|---|---|
| `sentiment_json_report.md` / `.html` | Sentiment JSON: Gemini 3.5 Flash Lite vs Gemma 4 31B |
| `injection_report.md` / `.html` | Prompt-injection robustness: Gemini 3.5 Flash Lite |
| `grounded_qa_report.md` / `.html` | Grounded QA with unanswerable questions: Gemini 3.5 Flash Lite |

The injection and grounded-QA reports were re-graded with `promptbench rescore` after the evaluator fixes. To regenerate them, run `python -m promptbench run experiments/<config>.yaml` with your own `GEMINI_API_KEY`.
