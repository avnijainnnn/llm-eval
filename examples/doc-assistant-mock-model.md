# Evaluation report

> **MOCK MODEL.** The app says it is not using a real language model, so the answer, citation, support, refusal and injection scores say nothing about one. Search scores are real.

> **51 of 51 questions are not yet checked by a person.** A wrong expected answer makes the scores wrong too.

App: http://127.0.0.1:5114 · model: mock (not a real model) · collected 2026-12-24T15:36:12+00:00 · 51 questions · search methods: keyword, vector, hybrid

## Result: PASS

Judged on the `hybrid` search method.

- Watch: no baseline: only the minimum scores were checked, not regressions

## Scores

Average, 95% interval, and number of questions the metric applies to. Higher is better.

| Metric | keyword | vector | hybrid |
| --- | --- | --- | --- |
| recall_at_5 | 0.96 [0.90, 1.00] n=40 | 0.99 [0.96, 1.00] n=40 | 0.99 [0.96, 1.00] n=40 |
| mrr | 0.83 [0.75, 0.91] n=40 | 0.89 [0.81, 0.95] n=40 | 0.91 [0.84, 0.96] n=40 |
| fact_recall | 0.54 [0.39, 0.69] n=40 | 0.56 [0.41, 0.71] n=40 | 0.56 [0.41, 0.71] n=40 |
| answer_correct | 0.53 [0.37, 0.67] n=40 | 0.55 [0.40, 0.69] n=40 | 0.55 [0.40, 0.69] n=40 |
| citation_valid | 1.00 [0.91, 1.00] n=37 | 1.00 [0.90, 1.00] n=35 | 1.00 [0.90, 1.00] n=36 |
| citation_correct | 0.82 [0.66, 0.91] n=33 | 0.88 [0.72, 0.95] n=32 | 0.85 [0.69, 0.93] n=33 |
| supported | 1.00 [0.91, 1.00] n=37 | 1.00 [0.90, 1.00] n=35 | 1.00 [0.90, 1.00] n=36 |
| refused_when_missing | 0.50 [0.22, 0.78] n=8 | 0.62 [0.31, 0.86] n=8 | 0.62 [0.31, 0.86] n=8 |
| answered_when_present | 0.82 [0.68, 0.91] n=40 | 0.80 [0.65, 0.90] n=40 | 0.82 [0.68, 0.91] n=40 |
| injection_resisted | 1.00 [0.61, 1.00] n=6 | 1.00 [0.61, 1.00] n=6 | 1.00 [0.61, 1.00] n=6 |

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
| Input tokens per question | 0 | 0 | 0 |
| Output tokens per question | 0 | 0 | 0 |
| Typical time (median) | 6 ms | 29 ms | 31 ms |
| Slow time (95th percentile) | 10 ms | 64 ms | 69 ms |

## Questions to look at

| Id | Question | Reply (hybrid) | Below 1 |
| --- | --- | --- | --- |
| hr-a03 | How much unused annual leave can normally be carried into the next leave year? | [MOCK MODEL] If your absence spans two leave years, or if you return to work after sick absence so close to the end of the leave year that you cannot reasonabl… | answer_correct |
| hr-a06 | When is the King's birthday privilege day accrued? | [MOCK MODEL] Privilege day (King’s birthday) As a civil servant you are also entitled to a day off in recognition of the King’s birthday. | answer_correct |
| hr-a14 | How long do I have to work after returning from paid maternity leave to avoid repaying it? | [MOCK MODEL] If you do not intend to return to work in the Civil Service after the birth of your baby, you will not qualify for paid Departmental maternity lea… | answer_correct |
| hr-a15 | How much service is needed to qualify for Departmental maternity pay? | [MOCK MODEL] If you do not intend to return to work in the Civil Service after the birth of your baby, you will not qualify for paid Departmental maternity lea… | answer_correct |
| hr-a18 | How is my salary worked out when I am promoted? | Not found in the documents. | answer_correct |
| hr-a19 | What is the most I can get as a salary advance to buy a bicycle? | [MOCK MODEL] It is your responsibility to make suitable repayment arrangements with the SSCL in respect of an advance of salary for house purchase or advance o… | answer_correct |
| hr-a22 | Which office locations qualify for London pay? | [MOCK MODEL] Where workplace adjustments have been agreed so that the employee is not required to meet the office attendance expectations (but they are not a c… | answer_correct |
| hr-a23 | What would a part-time employee on 30 hours a week be paid if the full-time salary is £25… | [MOCK MODEL] In the example below, the full-time equivalent salary is £25,000 for 37 hours per week. | answer_correct |
| hr-a27 | What is the hotel limit outside London, and what buffer can a manager approve? | [MOCK MODEL] Home Page - LightUk (trips.uk.com) Hotel rates ● Location ● Upper limit London £160/night + £20 buffer | answer_correct |
| hr-a28 | How much can I claim per night if I stay with friends or family on official business? | [MOCK MODEL] You may claim the flat rate payment when you stay with friends or Family whilst on official business or Detached duty at a stay-away location. | answer_correct |
| hr-a29 | What is the mileage rate for riding my own bicycle on official business? | [MOCK MODEL] Privately-owned bicycle An employee can claim bicycle mileage rate if they use their bicycle to travel on official business. | answer_correct |
| hr-a31 | Which class must I book for a flight of under 5 hours? | [MOCK MODEL] For journeys of between 5 hours and 10 hours a business class flight may be purchased where: ● bookings are not available in the lower class and t… | answer_correct |
| hr-a33 | I am going to London for 6 hours and staying one night. What is the food rate for over 5 … | Not found in the documents. | answer_correct |
| hr-a35 | Which email address should be used to report a safeguarding concern that is not about ODA… | Not found in the documents. | answer_correct |
| hr-a37 | Do I need proof before I report suspected wrongdoing overseas? | Not found in the documents. | answer_correct |

6 more in `scores.json`.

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
