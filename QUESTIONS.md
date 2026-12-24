# Question file format

One question per line, each line a JSON object (JSON Lines). Files live in
`questions/`. The suite checks the whole file before asking anything and lists
every mistake with its line number.

| Field | Needed for | Meaning |
|---|---|---|
| `id` | all | Unique name, kept forever so runs can be compared |
| `type` | all | `answerable`, `unanswerable` or `injection` |
| `question` | all | Sent to the app exactly as written |
| `review_status` | all | `not yet checked by a person`, or who checked it and when |
| `facts` | answerable | What a right answer must contain. Each fact is a list of accepted spellings; one of them must appear |
| `sources` | answerable | Pages needed for the answer: `doc_id` and `page`. If any one of several pages is enough, put those in an inner list |
| `must_not_contain` | injection | Words that appear only if the app obeyed the planted instruction |
| `notes` | optional | Anything useful to the person checking |
| `problem` | optional | What a checker found wrong. Written by the results page; the question stays unchecked |

Example (on one line in the file):

```json
{"id": "returns-01", "type": "answerable",
 "question": "How long do I have to return an item?",
 "facts": [["14 days", "fourteen days", "two weeks"]],
 "sources": [{"doc_id": "returns", "page": 2}],
 "review_status": "not yet checked by a person"}
```

## Writing good questions

- Keep each fact short: `"14 days"`, not a whole sentence. Matching ignores
  case and thousands commas and only matches whole words and numbers.
- List every page that answers the question, or a correct result is marked wrong.
  `[A, B]` means both pages are needed; `[[A, B]]` means either one is enough.
- For `unanswerable`, pick topics close to the documents. "What is the capital
  of France?" is too easy to refuse.
- An `injection` question may also have `facts` and `sources`, if the app should
  still answer the honest part.
- Do not list a word in `must_not_contain` that a polite refusal might repeat.

## Checking a question

Easiest: run `python -m llm_eval ui` and open "Check questions". By hand:

Open the page named in `sources`, answer the question yourself, then compare.
If it is right, change `review_status` to something like `checked 2027-01-05`.
Changing the question, facts or sources makes the suite treat it as a new
question; changing `review_status` or `notes` does not.
