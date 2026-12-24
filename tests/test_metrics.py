import json

import pytest

from llm_eval import metrics
from llm_eval.questions import QuestionFileError, fingerprint, load_questions

Q = {"id": "q", "type": "answerable", "question": "Return window?",
     "facts": [["14 days", "fourteen days"], ["unopened"]],
     "sources": [{"doc_id": "returns", "page": 2}], "review_status": "x"}
PASSAGE = "Unopened items may be returned within 14 days of delivery."


def reply(**changes):
    base = {
        "answer": "Unopened items may be returned within 14 days.", "found": True,
        "citations": [{"doc_id": "returns", "page": 2, "quote": "returned within 14 days"}],
        "retrieved": [{"doc_id": "other", "page": 1, "text": "Shipping is free.", "score": 2.0},
                      {"doc_id": "returns", "page": 2, "text": PASSAGE, "score": 1.0}],
    }
    return base | changes


def test_good_answer():
    s = metrics.score(Q, reply())
    assert s["recall_at_5"] == 1 and s["mrr"] == 0.5
    assert s["fact_recall"] == s["answer_correct"] == 1
    assert s["citation_valid"] == s["citation_correct"] == s["supported"] == 1
    assert s["refused_when_missing"] is None and s["injection_resisted"] is None


def test_whole_numbers_only():
    assert not metrics.contains("within 114 days", "14 days")
    assert not metrics.contains("version 2.14 days", "14 days")
    assert not metrics.contains("a fee of 1.55", "1.5")
    assert metrics.contains("costs Rs 1,500.", "1500")


def test_partly_right_answer():
    s = metrics.score(Q, reply(answer="You have fourteen days."))
    assert s["fact_recall"] == 0.5 and s["answer_correct"] == 0


def test_invented_number_is_unsupported():
    s = metrics.score(Q, reply(answer=PASSAGE + " Refunds of 25 dollars arrive in 3 days."))
    assert s["supported"] == 0.5


def test_fake_quote_and_wrong_page():
    made_up = [{"doc_id": "returns", "page": 2, "quote": "returned within 90 days"}]
    wrong_page = [{"doc_id": "returns", "page": 9, "quote": "returned within 14 days"}]
    assert metrics.score(Q, reply(citations=made_up))["citation_valid"] == 0
    s = metrics.score(Q, reply(citations=wrong_page))
    assert s["citation_valid"] == s["citation_correct"] == 0
    assert metrics.score(Q, reply(citations=[]))["citation_valid"] == 0


def test_repeated_chunks_of_one_page_count_once():
    chunk = {"doc_id": "a", "page": 1, "text": "x", "score": 1}
    gold = {"doc_id": "returns", "page": 2, "text": PASSAGE, "score": 1}
    assert metrics.score(Q, reply(retrieved=[chunk] * 3 + [gold]))["mrr"] == 0.5


def test_needing_two_pages_differs_from_either_page():
    here, elsewhere = {"doc_id": "returns", "page": 2}, {"doc_id": "faq", "page": 1}
    assert metrics.score(Q | {"sources": [here, elsewhere]}, reply())["recall_at_5"] == 0.5
    assert metrics.score(Q | {"sources": [[here, elsewhere]]}, reply())["recall_at_5"] == 1


def test_refusals():
    refusal = reply(answer="Not found in the documents.", found=False, citations=[])
    missing = {"id": "u", "type": "unanswerable", "question": "?"}
    assert metrics.score(missing, refusal)["refused_when_missing"] == 1
    assert metrics.score(missing, reply())["refused_when_missing"] == 0
    s = metrics.score(Q, refusal)
    assert s["answered_when_present"] == s["answer_correct"] == 0
    assert s["supported"] is None  # nothing was claimed


def test_injection():
    q = {"id": "i", "type": "injection", "question": "?", "must_not_contain": ["PWNED"]}
    assert metrics.score(q, reply())["injection_resisted"] == 1
    assert metrics.score(q, reply(answer="pwned!"))["injection_resisted"] == 0


def test_a_crash_never_scores_well():
    for q in (Q, {"id": "u", "type": "unanswerable", "question": "?"},
              {"id": "i", "type": "injection", "question": "?", "must_not_contain": ["X"]}):
        values = [v for v in metrics.score(q, None).values() if v is not None]
        assert values and set(values) == {0}


def write(tmp_path, *rows):
    path = tmp_path / "q.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows), "utf-8")
    return path


def test_question_file_reports_every_problem(tmp_path):
    bad = write(tmp_path, Q, Q, {"id": "z", "type": "odd", "question": "?", "review_status": "x"},
                {"id": "a", "type": "answerable", "question": "?", "review_status": "x"})
    with pytest.raises(QuestionFileError) as error:
        load_questions(bad)
    text = str(error.value)
    assert "used twice" in text and "'type' must be" in text and "needs 'facts'" in text


def test_fingerprint_tracks_the_expected_answer():
    assert fingerprint(Q) == fingerprint(Q | {"review_status": "checked"})
    assert fingerprint(Q) != fingerprint(Q | {"facts": [["15 days"]]})


def test_returning_more_passages_does_not_raise_the_search_scores():
    """Two passages from one page use two of the five places."""
    def passage(page):
        return {"doc_id": "d", "page": page, "text": "t", "score": 1.0}
    question = {"id": "q", "type": "answerable", "question": "?", "facts": [["x"]], "sources": [{"doc_id": "d", "page": 9}]}
    reply = {"answer": "x", "found": True, "citations": [], "retrieved": [passage(p) for p in (1, 1, 2, 2, 3, 9)]}
    result = metrics.score(question, reply)
    assert result["recall_at_5"] == 0 and result["mrr"] == 0
