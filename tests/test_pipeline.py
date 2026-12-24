"""End-to-end tests against the fake app, plus the judge, gate and labels."""
import csv
import json

import pytest

from llm_eval import __main__ as cli
from llm_eval import agreement, client, fake_app, gate, judge
from llm_eval.metrics import METRICS


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Point every output at a temporary folder and use a free port."""
    (tmp_path / "gate.json").write_text((cli.ROOT / "gate.json").read_text("utf-8"), "utf-8")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "FAKE_BASELINE", tmp_path / "fake.json")
    monkeypatch.setattr(cli, "APP_BASELINE", tmp_path / "app.json")
    monkeypatch.setattr(fake_app.running.__wrapped__, "__defaults__", (None, 0))
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return tmp_path


def run(*args):
    return cli.main(["run", "--fake", "--configs", "hybrid", *args])


@pytest.fixture
def baseline(workspace):
    assert run("--name", "good") == 0
    assert cli.main(["save-baseline", str(workspace / "runs/good")]) == 0
    return workspace


def test_unchanged_app_passes(baseline):
    assert run("--name", "same") == 0
    report = (baseline / "runs/same/report.md").read_text("utf-8")
    assert "FAKE APP" in report and "Result: PASS" in report


@pytest.mark.parametrize("worse, metric", [
    ("retrieval", "recall_at_5"),
    ("hallucinate", "supported"),
    ("citations", "citation_valid"),
    ("never-refuse", "refused_when_missing"),
    ("always-refuse", "answered_when_present"),
    ("injection", "injection_resisted"),
])
def test_each_kind_of_damage_fails_for_the_right_reason(baseline, worse, metric):
    assert run("--name", "bad", "--worse", worse) == 1
    result = json.loads((baseline / "runs/bad/scores.json").read_text("utf-8"))["gate"]
    assert any(f.startswith(metric) for f in result["failures"])


def test_saved_run_scores_the_same_without_the_app(baseline, monkeypatch):
    before = (baseline / "runs/good/scores.json").read_text("utf-8")
    monkeypatch.setattr(client, "ask", lambda *a: pytest.fail("the app was called"))
    assert cli.main(["score", str(baseline / "runs/good")]) == 0
    after = json.loads((baseline / "runs/good/scores.json").read_text("utf-8"))
    assert after["scores"] == json.loads(before)["scores"]


def test_app_not_running_is_exit_2(workspace):
    questions = cli.FAKE_QUESTIONS
    assert cli.main(["run", "--url", "http://127.0.0.1:9", "--questions", str(questions)]) == 2


def test_wrong_program_at_the_address_is_exit_2(workspace):
    with fake_app.running(port=0) as url:
        wrong = url + "/somewhere-else"
        assert cli.main(["run", "--url", wrong, "--questions", str(cli.FAKE_QUESTIONS)]) == 2


def test_busy_port_is_an_error_not_a_shared_port():
    with fake_app.running(port=0) as url:
        with pytest.raises(OSError):
            with fake_app.running(port=int(url.rsplit(":", 1)[1])):
                pass


def test_broken_app_cannot_become_the_baseline(workspace):
    run("--name", "bad", "--worse", "citations")
    assert cli.main(["save-baseline", str(workspace / "runs/bad")]) == 2


def test_http_errors_are_recorded(workspace):
    with fake_app.running(port=0) as url:
        reply, error, _ = client.ask(url, "hello", "nonsense")
        assert reply is None and error.startswith("HTTP 400")
        assert client.ask(url, "How long are books loaned?", "hybrid")[1] is None


def test_contract_check_finds_a_missing_field():
    good = fake_app.ask("How long are books loaned?", "keyword")
    assert client.contract_problem(good) is None
    assert "usage.cost_usd" in client.contract_problem(good | {"usage": {"input_tokens": 1, "output_tokens": 1}})
    assert "'page'" in client.contract_problem(good | {"citations": [{"doc_id": "a", "page": "1", "quote": "x"}]})


# --- gate rules, on hand-made scores ---

SETTINGS = {"config": "hybrid", "metrics": ["mrr"], "margin": 0.05, "alpha": 0.05, "large_drop": 0.25,
            "zero_tolerance": [], "floors": {}, "min_shared_share": 0.8, "max_cost_ratio": 1.5}


def decide(old, new, old_cost=1.0, new_cost=1.0, fake=None, mock_model=False, **settings):
    def scores(values):
        return {str(i): dict.fromkeys(METRICS) | {"mrr": v} for i, v in enumerate(values)}

    prints = {str(i): "same" for i in range(max(len(old), len(new)))}
    base = {"fake": None, "fingerprints": prints, "scores": {"hybrid": scores(old)},
            "costs": {"hybrid": {k: old_cost for k in scores(old)}}}
    return gate.check(SETTINGS | settings, scores(new), prints, {k: new_cost for k in scores(new)}, fake, base,
                      mock_model=mock_model)


def test_small_drop_on_few_questions_is_only_a_warning():
    result = decide([1] * 10, [1] * 9 + [0])
    assert result["passed"] and "could be noise" in result["warnings"][0]


def test_same_drop_on_many_questions_fails():
    assert not decide([1] * 100, [1] * 90 + [0] * 10)["passed"]


def test_tiny_but_certain_drop_passes():
    assert decide([1] * 200, [0.98] * 200)["passed"]


def test_large_drop_fails_even_when_it_could_be_noise():
    assert not decide([1] * 4, [1, 1, 1, 0])["passed"]


def test_zero_tolerance_and_cost():
    assert not decide([1] * 50, [1] * 49 + [0], zero_tolerance=["mrr"])["passed"]
    assert not decide([1] * 5, [1] * 5, new_cost=2.0)["passed"]


def test_refuses_an_unfair_comparison():
    with pytest.raises(gate.CannotCompare):
        decide([1] * 5, [1] * 5, fake="normal")
    with pytest.raises(gate.CannotCompare):
        decide([1] * 5, [1] * 5, mock_model=True)
    with pytest.raises(gate.CannotCompare):
        decide([1] * 5, [1] * 20)


# --- judge ---

def test_judge_reads_fenced_json_and_rejects_nonsense():
    text = 'Sure:\n```json\n{"claims": [{"claim": "a", "supported": false, "reason": "b"}]}\n```'
    assert judge.parse_verdict(text)[0]["supported"] is False
    for bad in ("no json", '{"claims": [{"claim": "a", "supported": "yes"}]}', '{"claims": [1]}'):
        with pytest.raises(judge.JudgeError):
            judge.parse_verdict(bad)


def test_judge_caches_verdicts_and_counts_failures(tmp_path, monkeypatch):
    reply = fake_app.ask("How long are books loaned?", "keyword")
    calls = []

    def answer(model, prompt):
        calls.append(prompt)
        return '{"claims": [{"claim": "a", "supported": true, "reason": ""}]}'

    monkeypatch.setattr(judge, "call_nvidia", answer)
    for _ in range(2):  # the second Judge must read the first one's file
        assert judge.Judge("nvidia", cache_path=tmp_path / "c.jsonl").claims("q", reply)[0]["supported"]
    assert len(calls) == 1

    monkeypatch.setattr(judge, "call_nvidia", lambda *a: "broken")
    j = judge.Judge("nvidia", cache_path=tmp_path / "other.jsonl")
    assert j.claims("q", reply) is None and len(j.errors) == 1
    assert not (tmp_path / "other.jsonl").exists()


def test_judge_without_a_key_stops_with_a_clear_message(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="NVIDIA_API_KEY"):
        judge.call_nvidia("m", "p")


def test_mock_judge_is_labelled(workspace):
    run("--name", "judged", "--judge", "mock")
    assert "MOCK: not a language model" in (workspace / "runs/judged/report.md").read_text("utf-8")


# --- agreement with people ---

def test_agreement_by_hand():
    human = [True] * 10 + [False] * 10
    rater = [True] * 8 + [False] * 2 + [False] * 9 + [True]
    m = agreement.measure(human, rater, raw_rate=0.45)
    assert (m["sensitivity"], m["specificity"]) == (0.8, 0.9)
    assert m["kappa"] == pytest.approx(0.7)
    assert m["corrected_rate"] == pytest.approx(0.5)


def test_one_sided_labels_do_not_crash():
    text = agreement.describe("x", agreement.measure([False] * 3, [False] * 3, 0.0))
    assert "cannot be measured" in text


def test_label_sheet_round_trip(baseline, capsys):
    run("--name", "bad", "--worse", "hallucinate")
    sheet, source = baseline / "labels.csv", str(baseline / "runs/bad")
    assert cli.main(["label-sheet", source, str(sheet), "--n", "10"]) == 0
    assert cli.main(["label-sheet", source, str(sheet)]) == 2  # never overwrites labels
    assert cli.main(["agreement", source, str(sheet)]) == 2  # nothing labelled yet

    with open(sheet, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 10
    for r in rows:
        r["has_unsupported_claim"] = "yes" if "voucher" in r["answer"] else "no"
    with open(sheet, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, agreement.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    capsys.readouterr()
    assert cli.main(["agreement", source, str(sheet)]) == 0
    assert "Same verdict as the person: 100%" in capsys.readouterr().out


def test_nvidia_request_asks_for_the_json_shape(monkeypatch):
    """Without this the default judge sometimes left out the last bracket."""
    sent = []

    class Reply:
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: None
        read = lambda self: b'{"choices": [{"message": {"content": "ok"}}]}'

    monkeypatch.setenv("NVIDIA_API_KEY", "test-only")
    monkeypatch.setattr(judge.urllib.request, "urlopen", lambda r, timeout: sent.append(json.loads(r.data)) or Reply())
    assert judge.call_nvidia("m", "p") == "ok"
    assert sent[0]["response_format"]["json_schema"]["schema"] == judge.SCHEMA
