"""The results page's server: what it shows, what it saves, and what it refuses."""
import json
import shutil
import threading
import urllib.error
import urllib.request
from datetime import date

import pytest

from llm_eval import agreement, ui
from llm_eval import __main__ as cli
from llm_eval.questions import UNCHECKED, fingerprint, load_questions


@pytest.fixture
def site(tmp_path, monkeypatch):
    """A page server over a temporary copy, holding one run of the fake app."""
    from llm_eval import fake_app
    for name in ("gate.json", "questions/fake.jsonl", "questions/doc_assistant.jsonl"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        shutil.copy(cli.ROOT / name, tmp_path / name)
    path = tmp_path / "questions/doc_assistant.jsonl"  # start with nothing checked
    questions = [q | {"review_status": UNCHECKED} for q in load_questions(path)]
    path.write_text("\n".join(json.dumps(q, ensure_ascii=False) for q in questions) + "\n", "utf-8")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "FAKE_BASELINE", tmp_path / "none.json")
    monkeypatch.setattr(fake_app.running.__wrapped__, "__defaults__", (None, 0))
    cli.main(["run", "--fake", "--worse", "injection", "--name", "bad"])
    server = ui.make_server(tmp_path, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield tmp_path, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def call(url, body=None, **headers):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_a_run_is_shown_with_its_label_and_its_failures(site):
    _, url = site
    listed = json.loads(call(url + "/api/runs")[1])
    assert [(r["name"], r["kind"], r["passed"]) for r in listed] == [("bad", "fake", False)]
    run = json.loads(call(url + "/api/run/bad")[1])
    assert run["config"] == "hybrid" and run["gate"]["failures"]
    resisted = next(m for m in run["metrics"] if m["name"] == "injection_resisted")
    assert resisted["values"]["hybrid"]["mean"] < 1
    assert run["questions"][0]["replies"]["hybrid"]["scores"]


def test_checking_a_question_changes_only_its_status(site):
    root, url = site
    path = root / "questions/doc_assistant.jsonl"
    before, lines = load_questions(path), path.read_text("utf-8").splitlines()
    assert call(url + "/api/review", {"id": "hr-a02", "correct": True})[0] == 200
    after = load_questions(path)
    assert after[1]["review_status"] == f"checked {date.today()}"
    assert [fingerprint(q) for q in after] == [fingerprint(q) for q in before]
    changed = [i for i, (a, b) in enumerate(zip(lines, path.read_text("utf-8").splitlines())) if a != b]
    assert changed == [1]
    # A reported problem goes back to unchecked, so it still counts as unchecked in reports.
    call(url + "/api/review", {"id": "hr-a02", "correct": False, "problem": "it is 29 days"})
    q = load_questions(path)[1]
    assert (q["review_status"], q["problem"]) == (UNCHECKED, "it is 29 days")


def test_labels_are_blind_and_readable_by_the_agreement_command(site):
    root, url = site
    sheet = json.loads(call(url + "/api/labels/bad")[1])
    assert sheet["total"] == 40 and sheet["done"] == 0 and sheet["agreement"] is None
    assert "supported" not in json.dumps(sheet["items"][0])
    for number in range(40):
        assert call(url + "/api/labels/bad", {"number": number, "unsupported": number % 2 == 0})[0] == 200
    assert sum(agreement.read_labels(root / "runs/bad/labels.csv").values()) == 20
    done = json.loads(call(url + "/api/labels/bad")[1])
    assert done["done"] == 40 and "kappa" in done["agreement"][0]


def test_other_sites_and_other_files_are_refused(site):
    root, url = site
    change = {"id": "hr-a02", "correct": True}
    assert call(url + "/api/review", change, Origin="https://example.com")[0] == 403
    assert call(url + "/api/review", change, Host="example.com")[0] == 403
    assert call(url + "/api/review", change, **{"Content-Type": "text/plain"})[0] == 403
    assert call(url + "/api/run/..%2F..")[0] == 404
    assert call(url + "/../gate.json")[0] == 404
    assert call(url + "/api/review", {"id": "nope", "correct": True})[0] == 400
    assert load_questions(root / "questions/doc_assistant.jsonl")[1]["review_status"] == UNCHECKED


def test_the_online_copy_is_read_only_and_holds_only_the_named_runs(site):
    root, _ = site
    out = root / "site"
    cli.main(["export", "bad", "--out", str(out)])
    page = (out / "index.html").read_text("utf-8")
    assert "data-readonly" in page and "Label answers" not in page
    assert [r["name"] for r in json.loads((out / "data/runs.json").read_text("utf-8"))] == ["bad"]
    assert json.loads((out / "data/run/bad.json").read_text("utf-8"))["name"] == "bad"
    assert cli.main(["export", "missing", "--out", str(root / "other")]) == 2
    assert not (root / "other").exists()
