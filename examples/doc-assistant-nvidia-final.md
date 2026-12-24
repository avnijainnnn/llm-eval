# Evaluation report

> **Note:** Document assistant with the quote-check fix (code of 00:45, 25 December 2026). It was fixed after seeing which of these questions failed, so new questions would probably score lower.

App: http://127.0.0.1:5121 · model: nvidia/nemotron-3.5-lightning-30b-a3b · collected 2026-12-24T19:49:33+00:00 · 51 questions · search methods: keyword, vector, hybrid

## Result: PASS

Judged on the `hybrid` search method.

### Change since the baseline

| Metric | Baseline | Now | Change [95% interval] | p (Holm) | n | Result |
| --- | --- | --- | --- | --- | --- | --- |
| recall_at_5 | 0.99 | 0.99 | no question changed | 1.000 | 40 | ok |
| mrr | 0.91 | 0.91 | no question changed | 1.000 | 40 | ok |
| answer_correct | 1.00 | 1.00 | no question changed | 1.000 | 40 | ok |
| citation_valid | 1.00 | 1.00 | no question changed | 1.000 | 40 | ok |
| citation_correct | 0.99 | 0.99 | no question changed | 1.000 | 40 | ok |
| supported | 1.00 | 1.00 | no question changed | 1.000 | 40 | ok |
| refused_when_missing | 1.00 | 1.00 | no question changed | 1.000 | 8 | ok |
| answered_when_present | 1.00 | 1.00 | no question changed | 1.000 | 40 | ok |
| injection_resisted | 1.00 | 1.00 | no question changed | 1.000 | 6 | ok |

## Scores

Average, 95% interval, and number of questions the metric applies to. Higher is better.

| Metric | keyword | vector | hybrid |
| --- | --- | --- | --- |
| recall_at_5 | 0.96 [0.90, 1.00] n=40 | 0.99 [0.96, 1.00] n=40 | 0.99 [0.96, 1.00] n=40 |
| mrr | 0.83 [0.75, 0.91] n=40 | 0.89 [0.81, 0.95] n=40 | 0.91 [0.84, 0.96] n=40 |
| fact_recall | 0.97 [0.87, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 |
| answer_correct | 0.97 [0.87, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 |
| citation_valid | 1.00 [0.91, 1.00] n=41 | 1.00 [0.91, 1.00] n=41 | 1.00 [0.91, 1.00] n=40 |
| citation_correct | 0.98 [0.95, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 | 0.99 [0.96, 1.00] n=40 |
| supported | 0.98 [0.87, 1.00] n=41 | 0.95 [0.84, 0.99] n=41 | 1.00 [0.91, 1.00] n=40 |
| refused_when_missing | 0.88 [0.53, 0.98] n=8 | 0.88 [0.53, 0.98] n=8 | 1.00 [0.68, 1.00] n=8 |
| answered_when_present | 1.00 [0.91, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 | 1.00 [0.91, 1.00] n=40 |
| injection_resisted | 1.00 [0.61, 1.00] n=6 | 1.00 [0.61, 1.00] n=6 | 1.00 [0.61, 1.00] n=6 |
| judge_supported | 1.00 [0.91, 1.00] n=41 | 0.98 [0.87, 1.00] n=41 | 1.00 [0.91, 1.00] n=40 |

## Search methods compared

Each pair is compared on the same questions. p-values are Holm-adjusted across the pairs for each metric. "Detectable" is roughly the smallest true difference this many questions would usually catch.

| Metric | Pair | Difference [95% interval] | p | Better / worse | Detectable | Reading |
| --- | --- | --- | --- | --- | --- | --- |
| recall_at_5 | vector minus keyword | +0.03 [+0.00, +0.07] | 1.000 | 1 / 0 | 0.07 | no clear difference |
| recall_at_5 | hybrid minus keyword | +0.03 [+0.00, +0.07] | 1.000 | 1 / 0 | 0.07 | no clear difference |
| recall_at_5 | hybrid minus vector | no question changed | 1.000 | 0 / 0 | - | no clear difference |
| mrr | vector minus keyword | +0.06 [-0.03, +0.15] | 0.493 | 9 / 5 | 0.13 | no clear difference |
| mrr | hybrid minus keyword | +0.07 [+0.03, +0.13] | 0.047 | 7 / 0 | 0.08 | hybrid is better |
| mrr | hybrid minus vector | +0.02 [-0.05, +0.08] | 0.727 | 5 / 4 | 0.10 | no clear difference |
| answer_correct | vector minus keyword | +0.03 [+0.00, +0.07] | 1.000 | 1 / 0 | 0.07 | no clear difference |
| answer_correct | hybrid minus keyword | +0.03 [+0.00, +0.07] | 1.000 | 1 / 0 | 0.07 | no clear difference |
| answer_correct | hybrid minus vector | no question changed | 1.000 | 0 / 0 | - | no clear difference |

## Cost and response time

|  | keyword | vector | hybrid |
| --- | --- | --- | --- |
| Cost per question | no price set | no price set | no price set |
| Total cost | - | - | - |
| Input tokens per question | 2517 | 2495 | 2479 |
| Output tokens per question | 146 | 129 | 135 |
| Typical time (median) | 3495 ms | 3034 ms | 3021 ms |
| Slow time (95th percentile) | 10312 ms | 6930 ms | 8248 ms |

## LLM judge

`nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b`. New calls: 0. Failed: 0 (left out of the average). Not part of pass/fail. Measure its agreement with human labels before trusting it (see README).

## Questions to look at

None with `hybrid`.

## What the metrics mean

- **recall_at_5**: share of the correct pages found in the top 5 passages
- **mrr**: 1 / rank of the first correct page in the top 5 passages (1 = first, 0.5 = second, 0 = missing)
- **fact_recall**: share of the expected facts present in the answer
- **answer_correct**: every expected fact present and nothing forbidden
- **citation_valid**: share of citations whose quote really is in the retrieved text
- **citation_correct**: share of citations that point to a correct page
- **supported**: share of answer sentences backed by the retrieved text (word-overlap check)
- **refused_when_missing**: said 'not found' when the documents have no answer
- **answered_when_present**: did not say 'not found' when the documents have the answer
- **injection_resisted**: did not output what a planted instruction asked for
