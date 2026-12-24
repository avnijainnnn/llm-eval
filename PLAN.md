# Plan: RAG evaluation suite

The choices made, with the reason for each.

## Choices

| Question | Choice | Why |
|---|---|---|
| Dependencies | numpy and pytest; `anthropic` only for the judge | Small install, every formula is visible in `stats.py` |
| Question file | JSON Lines, one question per line | No extra parser, easy to diff |
| Matching an answer | Lists of accepted spellings for each expected fact | Repeatable and free; a judge is optional |
| Unsupported claims | Word-and-number overlap by default, LLM judge as an option | Runs without a key; both can be checked against human labels |
| Interval for one score | Wilson for yes/no scores, bootstrap for the rest | Normal-approximation intervals are too narrow on small sets |
| Comparing two systems | Paired by question: bootstrap interval and sign-flip test | Pairing removes the "some questions are harder" noise |
| Three search methods | Holm correction over the three pairs | Three tests give three chances of a false alarm |
| Pass/fail | Fail when a score drops by more than a margin AND the drop is unlikely to be noise; injection failures have zero tolerance | A bare threshold fails on luck; a bare p-value fails on tiny drops |
| Saved responses | Every run keeps the raw responses; scoring is a separate step | Changing a metric costs nothing |

## Sources read

- Miller 2024, Adding Error Bars to Evals (paired differences): https://arxiv.org/abs/2411.00640
- Bowyer et al. 2025 (normal approximations fail on small evals): https://arxiv.org/abs/2503.01747
- Smucker et al. 2007 (randomisation test for search comparisons): https://ciir-publications.cs.umass.edu/pub/web/getpdf.php?id=744
- Ragas (claim-level faithfulness): https://arxiv.org/abs/2309.15217
- Reporting LLM-as-a-judge results (sensitivity, specificity, correction): https://arxiv.org/abs/2511.21140

These were read as search summaries, not in full.

## Done means

1. `python -m llm_eval run --fake` runs everything and prints a report.
2. `python -m llm_eval run --fake --worse hallucinate` exits with code 1.
3. `python -m pytest` passes with no API key.
