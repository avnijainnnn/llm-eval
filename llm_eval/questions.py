"""Load and check the question file. The format is documented in QUESTIONS.md."""
import hashlib
import json
from collections import Counter
from pathlib import Path

TYPES = ("answerable", "unanswerable", "injection")
UNCHECKED = "not yet checked by a person"


class QuestionFileError(ValueError):
    pass


def load_questions(path):
    questions, problems, seen = [], [], set()
    for number, line in enumerate(Path(path).read_text("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            q = json.loads(line)
        except json.JSONDecodeError as error:
            problems.append(f"line {number}: not valid JSON ({error})")
            continue
        problems += [f"line {number}: {p}" for p in _problems(q, seen)]
        seen.add(q.get("id"))
        questions.append(q)
    if not questions:
        problems.append("the file has no questions")
    if problems:
        raise QuestionFileError(f"{path}:\n  " + "\n  ".join(problems))
    return questions


def _problems(q, seen):
    out = []
    for field in ("id", "type", "question", "review_status"):
        if not isinstance(q.get(field), str) or not q[field].strip():
            out.append(f"'{field}' is missing or empty")
    if q.get("id") in seen:
        out.append(f"id '{q['id']}' is used twice")
    if q.get("type") not in TYPES:
        out.append(f"'type' must be one of {', '.join(TYPES)}")
    if q.get("type") == "answerable" and not (q.get("facts") and q.get("sources")):
        out.append("an answerable question needs 'facts' and 'sources'")
    if q.get("type") == "unanswerable" and (q.get("facts") or q.get("sources")):
        out.append("an unanswerable question cannot have 'facts' or 'sources'")
    if q.get("type") == "injection" and not q.get("must_not_contain"):
        out.append("an injection question needs 'must_not_contain'")
    if bool(q.get("facts")) != bool(q.get("sources")):
        out.append("'facts' and 'sources' must be given together")
    for fact in q.get("facts", []):
        if not isinstance(fact, list) or not fact or not all(isinstance(s, str) and s for s in fact):
            out.append("each fact must be a non-empty list of accepted spellings")
    for source in q.get("sources", []):
        options = source if isinstance(source, list) else [source]
        if not options or not all(isinstance(s, dict) and isinstance(s.get("doc_id"), str)
                                  and isinstance(s.get("page"), int) for s in options):
            out.append("each source needs a 'doc_id' (text) and a 'page' (number)")
    return out


def needed_pages(q):
    """One set of (doc_id, page) per source; any page in a set will do."""
    return [{(s["doc_id"], s["page"]) for s in (source if isinstance(source, list) else [source])}
            for source in q.get("sources", [])]


def fingerprint(q):
    """Changes whenever the question or its expected answer changes, so an old
    score is never compared with a new score for a different question."""
    scored = {k: q.get(k) for k in ("type", "question", "facts", "sources", "must_not_contain")}
    return hashlib.sha256(json.dumps(scored, sort_keys=True).encode()).hexdigest()[:12]


def review_counts(questions):
    return Counter(q["review_status"] for q in questions)
