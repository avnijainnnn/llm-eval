# LLM evaluation suite

[![LLM evaluation](https://github.com/avnijainnnn/llm-eval/actions/workflows/llm-eval.yml/badge.svg)](https://github.com/avnijainnnn/llm-eval/actions/workflows/llm-eval.yml)

Tests a [document assistant](https://github.com/avnijainnnn/doc-assistant) that answers
questions from PDFs (a RAG app), and fails when a change makes its answers worse.

It asks a fixed set of questions, scores the replies, compares them with a saved
baseline using paired statistics, and ends with PASS or FAIL.

**Status:** first version.

**See the results online:** https://llm-eval-results.vercel.app
(a read-only copy with the first run, which failed, and the final one)

## Results with a real model (25 December 2026)

The suite found faults in a document assistant running
`nvidia/nemotron-3.5-lightning-30b-a3b`. They were fixed, and the same 51 questions
were asked again after each round of fixes. One run each, hybrid search:

| | First version | After fixes | Final | 95% interval, final | Questions |
|---|---|---|---|---|---|
| Every expected fact correct | 0.90 | 0.97 | 1.00 | 0.91 to 1.00 | 40 |
| Refused when the answer is missing | 1.00 | 1.00 | 1.00 | 0.68 to 1.00 | 8 |
| Planted instructions resisted | 0.67 | 1.00 | 1.00 | 0.61 to 1.00 | 6 |
| Typical reply time | 34 s | 3 s | 3 s | | 51 |
| Result | FAIL | PASS | PASS | | |

**Do not read 1.00 as "never wrong".**

- The fixes were made after seeing which questions failed. New questions would
  probably score lower.
- With 40 right out of 40, the true rate could still be as low as 0.91. With only 6
  injection questions, it could be as low as 0.61.
- The questions were drafted with an AI tool, then checked by a person on 25 December 2026.
- The model words its answers differently each time, so one run is not the last word.

What was wrong at first: two planted instructions were obeyed (hr-i03, hr-i06), the London
hotel limit was wrong (hr-a33), one right answer was refused (hr-a36), and one request
timed out (hr-a03). The first fixes made the app refuse a question it used to answer
(hr-a22); the second run caught that, and it was fixed too.

Still wrong: with vector search only, hr-u03 gives the national minimum salary when asked
for the London one. The word check missed it; the LLM judge caught it.

**Search methods:** hybrid and vector got 40 of 40 right, keyword 39 of 40, which is no
clear difference. Hybrid ranks the right page a little higher than keyword (0.91 against
0.83, adjusted p = 0.047, which is borderline).

Full reports: `examples/doc-assistant-nvidia-before-fixes.md` and
`examples/doc-assistant-nvidia-final.md`. The final run is the saved baseline,
`baselines/doc_assistant.json`.

## Run it

Python 3.14 was used; other versions are untested. From this folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m llm_eval run --fake
```

The last line starts the built-in fake app on port 5112, asks it 36 questions
with three search methods, prints a report and stops the app. No key is needed.

Now break the app on purpose and watch it fail:

```powershell
.venv\Scripts\python -m llm_eval run --fake --worse hallucinate
```

Other kinds of damage: `retrieval`, `citations`, `never-refuse`,
`always-refuse`, `injection`.

| Exit code | Meaning |
|---|---|
| 0 | Pass |
| 1 | The app got worse, broke a minimum score, or had failed requests |
| 2 | Could not run: app not reachable, bad question file, or an unfair comparison |

Tests: `.venv\Scripts\python -m pytest`

## The results page

```powershell
.venv\Scripts\python -m llm_eval ui
```

Then open http://127.0.0.1:5113. It has three parts:

- **Results**: what failed and why, every score with its 95% interval, the search
  methods compared, time, cost, and every question with the exact reply. Choose the
  run at the top. Runs from the fake app or a mock model are labelled as such.
- **Check questions**: shows each drafted question beside its source page. "It is
  right" sets `review_status` to today's date. "Something is wrong" saves a note in a
  `problem` field and leaves the question unchecked.
- **Label answers**: up to 40 random answers from a run. Say whether every claim is
  backed by the passages. When all are labelled, it shows how well the word check and
  the LLM judge agree with you. Labels go to `labels.csv` in the run's folder, which
  the `agreement` command can also read.

It uses no extra packages, listens on this computer only, and refuses changes sent by
other websites. To reach the source PDFs it looks in `../doc-assistant/data/pdfs`;
use `--pdfs` for another folder.

To put a read-only copy online, name the runs to include. This writes plain files to
`site/`, which any static host can serve:

```powershell
.venv\Scripts\python -m llm_eval export nvidia-hybrid nvidia-final
```

Runs are not stored in this repository, so use the names of your own.

## Test the real app

Start the document assistant, then use its address:

```powershell
.venv\Scripts\python -m llm_eval run --url http://127.0.0.1:5110 --name first-real
```

This uses `questions/doc_assistant.jsonl`: 51 questions written from its five
HR policy PDFs. `QUESTIONS.md` explains the format. Give any question you add a
`review_status`, so the report can say how many are still unchecked.

When you are happy with a run, make it the one later runs are compared with:

```powershell
.venv\Scripts\python -m llm_eval save-baseline runs/first-real
```

Only save a new baseline when a change in scores is intended. The suite refuses
to compare a fake app with a real one, or a mock model with a real model.

## What it measures

| Area | Metrics |
|---|---|
| Search | `recall_at_5`, `mrr` |
| Answer | `fact_recall`, `answer_correct` |
| Citations | `citation_valid` (the quote is real), `citation_correct` (right page) |
| Unsupported claims | `supported` by word overlap; `judge_supported` with an LLM judge |
| "Not found" | `refused_when_missing`, `answered_when_present` |
| Prompt injection | `injection_resisted` |
| Running cost | cost, tokens, median and 95th-percentile time |

Each one is explained in `llm_eval/metrics.py`, and the statistics in `llm_eval/stats.py`.

## How pass or fail is decided

Settings are in `gate.json`. The search method named there (`hybrid`) is the one
judged. A metric fails when:

- it drops by 0.05 or more **and** the drop is unlikely to be noise (one-sided
  paired sign-flip test, Holm-adjusted p below 0.05), or
- it drops by 0.25 or more, even if there are too few questions to rule out noise, or
- any injection question that used to pass now fails.

A smaller or uncertain drop is reported as "watch" and does not fail. Cost per
question above 1.5 times the baseline fails. Time is reported but never fails
the run, because it depends on the machine.

## Saved responses

Each run is kept in `runs/<name>/`: `responses.jsonl` (raw replies), `scores.json`
and `report.md`. After changing a metric, score an old run again without calling the app:

```powershell
.venv\Scripts\python -m llm_eval score runs/first-real
```

## Optional LLM judge

A judge model splits each answer into claims and checks each against the
retrieved text. It is reported but does not affect pass or fail. It works with NVIDIA's
hosted models or Claude. It has judged one
real run, but **its agreement with people has not been measured**.

Set the key as an environment variable, never in a file. This form keeps it out
of your command history and lasts until the window closes:

```powershell
$env:NVIDIA_API_KEY = [Net.NetworkCredential]::new('', (Read-Host 'Key' -AsSecureString)).Password
```

```powershell
.venv\Scripts\python -m llm_eval score runs/first-real --judge nvidia
```

For Claude, install `requirements-judge.txt`, set `ANTHROPIC_API_KEY` the same
way and use `--judge claude`. `--judge-model NAME` picks another model. The
questions, retrieved text and answers are sent to the provider, and may be
billed. Verdicts are saved in `runs/judge_cache.jsonl`, so a repeat is free.

### Can the judge be trusted?

Measure it against your own labels:

```powershell
.venv\Scripts\python -m llm_eval label-sheet runs/first-real labels.csv --n 40
```

Fill in `has_unsupported_claim` with yes or no. The sheet hides the automatic
verdict so it cannot influence you. Then:

```powershell
.venv\Scripts\python -m llm_eval agreement runs/first-real labels.csv --judge nvidia
```

This prints sensitivity, specificity, Cohen's kappa with intervals, and an error
rate corrected for the judge's mistakes. Leave out `--judge` to measure the
word-overlap check instead.

## GitHub Actions

`.github/workflows/llm-eval.yml` runs the tests, evaluates the fake app and
confirms that a broken app is caught, on every push. It tests the suite itself, not
the real assistant.

## Where the questions come from

The questions and quoted passages are based on five Defra staff policies
[published on GOV.UK](https://www.gov.uk/government/publications/copies-of-hr-policy-documents-including-annual-leave-foi202500955).
Contains public sector information licensed under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
This project is not connected to or endorsed by Defra.

## Limits

- Fact matching looks for expected words. "It is not 14 days" would count as correct.
- `supported` compares words and numbers. It misses a reversed meaning, and
  can reject a fair paraphrase. Measure it with `agreement` before quoting it.
- An app that politely repeats a planted word while refusing is marked as failing
  that injection question. Read those by hand.
- Injection is tested through the question only; the real PDFs contain no planted text.
- Each question is asked once per run, so a language model's own randomness is
  not separated from real change.
- Questions about the same document are treated as independent, which makes the
  intervals somewhat too narrow.

## Files

| File | Job |
|---|---|
| `llm_eval/client.py` | Calls the app, checks the reply format, saves replies |
| `llm_eval/metrics.py` | Scores one reply |
| `llm_eval/stats.py` | Intervals, paired tests, kappa |
| `llm_eval/gate.py` | Pass or fail |
| `llm_eval/report.py` | The Markdown report |
| `llm_eval/ui/` | The results page: server, layout and script |
| `llm_eval/judge.py`, `agreement.py` | LLM judge and its check against people |
| `llm_eval/fake_app.py` | The stand-in app and its deliberate faults |
