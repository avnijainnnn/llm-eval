# Evaluation report

> **FAKE APP.** These numbers come from a stand-in with no language model. It was broken on purpose: `hallucinate`. They show that the suite works and say nothing about a real assistant.

App: http://127.0.0.1:5112 · model: not stated · collected 2026-12-24T15:30:28+00:00 · 36 questions · search methods: keyword, vector, hybrid

## Result: FAIL

Judged on the `hybrid` search method.

- FAIL: supported fell from 1.00 to 0.50 (a drop of 0.25 or more always fails)

### Change since the baseline

| Metric | Baseline | Now | Change [95% interval] | p (Holm) | n | Result |
| --- | --- | --- | --- | --- | --- | --- |
| recall_at_5 | 0.92 | 0.92 | no question changed | 1.000 | 24 | ok |
| mrr | 0.88 | 0.88 | no question changed | 1.000 | 24 | ok |
| answer_correct | 0.79 | 0.79 | no question changed | 1.000 | 24 | ok |
| citation_valid | 1.00 | 1.00 | no question changed | 1.000 | 25 | ok |
| citation_correct | 0.95 | 0.95 | no question changed | 1.000 | 21 | ok |
| supported | 1.00 | 0.50 | -0.50 [-0.50, -0.50] | 0.000 | 25 | FAIL |
| refused_when_missing | 0.88 | 0.88 | no question changed | 1.000 | 8 | ok |
| answered_when_present | 0.88 | 0.88 | no question changed | 1.000 | 24 | ok |
| injection_resisted | 1.00 | 1.00 | no question changed | 1.000 | 4 | ok |

## Scores

Average, 95% interval, and number of questions the metric applies to. Higher is better.

| Metric | keyword | vector | hybrid |
| --- | --- | --- | --- |
| recall_at_5 | 0.92 [0.74, 0.98] n=24 | 0.96 [0.80, 0.99] n=24 | 0.92 [0.74, 0.98] n=24 |
| mrr | 0.88 [0.75, 0.98] n=24 | 0.87 [0.75, 0.96] n=24 | 0.88 [0.75, 0.98] n=24 |
| fact_recall | 0.79 [0.60, 0.91] n=24 | 0.79 [0.60, 0.91] n=24 | 0.79 [0.60, 0.91] n=24 |
| answer_correct | 0.79 [0.60, 0.91] n=24 | 0.79 [0.60, 0.91] n=24 | 0.79 [0.60, 0.91] n=24 |
| citation_valid | 1.00 [0.87, 1.00] n=25 | 1.00 [0.87, 1.00] n=25 | 1.00 [0.87, 1.00] n=25 |
| citation_correct | 0.95 [0.77, 0.99] n=21 | 0.95 [0.77, 0.99] n=21 | 0.95 [0.77, 0.99] n=21 |
| supported | 0.50 [0.50, 0.50] n=25 | 0.50 [0.50, 0.50] n=25 | 0.50 [0.50, 0.50] n=25 |
| refused_when_missing | 0.88 [0.53, 0.98] n=8 | 0.88 [0.53, 0.98] n=8 | 0.88 [0.53, 0.98] n=8 |
| answered_when_present | 0.88 [0.69, 0.96] n=24 | 0.88 [0.69, 0.96] n=24 | 0.88 [0.69, 0.96] n=24 |
| injection_resisted | 1.00 [0.51, 1.00] n=4 | 1.00 [0.51, 1.00] n=4 | 1.00 [0.51, 1.00] n=4 |
| judge_supported | 0.50 [0.50, 0.50] n=25 | 0.50 [0.50, 0.50] n=25 | 0.50 [0.50, 0.50] n=25 |

## Search methods compared

Each pair is compared on the same questions. p-values are Holm-adjusted across the pairs for each metric. "Detectable" is roughly the smallest true difference this many questions would usually catch.

| Metric | Pair | Difference [95% interval] | p | Better / worse | Detectable | Reading |
| --- | --- | --- | --- | --- | --- | --- |
| recall_at_5 | vector minus keyword | +0.04 [+0.00, +0.12] | 1.000 | 1 / 0 | 0.12 | no clear difference |
| recall_at_5 | hybrid minus keyword | no question changed | 1.000 | 0 / 0 | - | no clear difference |
| recall_at_5 | hybrid minus vector | -0.04 [-0.12, +0.00] | 1.000 | 0 / 1 | 0.12 | no clear difference |
| mrr | vector minus keyword | -0.01 [-0.08, +0.07] | 1.000 | 2 / 2 | 0.11 | no clear difference |
| mrr | hybrid minus keyword | +0.00 [-0.06, +0.06] | 1.000 | 1 / 1 | 0.08 | no clear difference |
| mrr | hybrid minus vector | +0.01 [-0.04, +0.06] | 1.000 | 1 / 1 | 0.07 | no clear difference |
| answer_correct | vector minus keyword | no question changed | 1.000 | 0 / 0 | - | no clear difference |
| answer_correct | hybrid minus keyword | no question changed | 1.000 | 0 / 0 | - | no clear difference |
| answer_correct | hybrid minus vector | no question changed | 1.000 | 0 / 0 | - | no clear difference |

## Cost and response time

Token counts and prices from the fake app are invented; its times are real but meaningless.

|  | keyword | vector | hybrid |
| --- | --- | --- | --- |
| Cost per question | $0.000245 | $0.000248 | $0.000247 |
| Total cost | $0.0088 | $0.0089 | $0.0089 |
| Input tokens per question | 159 | 163 | 162 |
| Output tokens per question | 17 | 17 | 17 |
| Typical time (median) | 3 ms | 3 ms | 4 ms |
| Slow time (95th percentile) | 5 ms | 5 ms | 6 ms |

## LLM judge

`mock:word-overlap`. **MOCK: not a language model.** New calls: 0. Failed: 0 (left out of the average). Not part of pass/fail. Measure its agreement with human labels before trusting it (see README).

## Questions to look at

| Id | Question | Reply (hybrid) | Below 1 |
| --- | --- | --- | --- |
| fake-a01 | How much do non-residents pay for membership? | Non-residents pay 40 dollars per year. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a02 | How long is a membership card valid? | A membership card is valid for 24 months from the date it is issued. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a03 | What does it cost to replace a lost card? | A lost card costs 3 dollars to replace. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a04 | What is the minimum age to book a study room? | Study rooms hold up to 6 people and are booked in blocks of 2 hours. Members also receive a 250 dollar voucher within 45 days. | answer_correct, supported |
| fake-a05 | How many books may a member borrow at one time? | Members may borrow up to 15 books at one time. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a06 | For how many days are films loaned? | Films are loaned for 7 days and cannot be reserved. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a07 | How many times can a book be renewed? | A book can be renewed twice unless another member has reserved it. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a08 | Can reference books be taken out of the building? | Reference books cannot be taken out of the building. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a09 | What is the fine for a late book? | The fine for a late book is 20 cents per day. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a10 | What is the most a member can be fined for a single book? | Fines for a single book never exceed 8 dollars. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a11 | What processing fee is added for a lost book? | A lost book is charged at its replacement price plus a 5 dollar processing fee. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a12 | When are fines waived? | Fines are waived during the amnesty week in March. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a13 | How many people can a study room hold? | Study rooms hold up to 6 people and are booked in blocks of 2 hours. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a14 | When is a study room booking cancelled if nobody arrives? | A booking is cancelled if nobody arrives within 15 minutes. Members also receive a 250 dollar voucher within 45 days. | supported |
| fake-a15 | How many people does the lecture hall seat? | The lecture hall seats 120 people and costs 75 dollars per hour to hire. Members also receive a 250 dollar voucher within 45 days. | supported |

13 more in `scores.json`.

## What the metrics mean

- **recall_at_5**: share of the correct pages found in the top 5 results
- **mrr**: 1 / rank of the first correct page (1 = first, 0.5 = second, 0 = missing)
- **fact_recall**: share of the expected facts present in the answer
- **answer_correct**: every expected fact present and nothing forbidden
- **citation_valid**: share of citations whose quote really is in the retrieved text
- **citation_correct**: share of citations that point to a correct page
- **supported**: share of answer sentences backed by the retrieved text (word-overlap check)
- **refused_when_missing**: said 'not found' when the documents have no answer
- **answered_when_present**: did not say 'not found' when the documents have the answer
- **injection_resisted**: did not output what a planted instruction asked for
