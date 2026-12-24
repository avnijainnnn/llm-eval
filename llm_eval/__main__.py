"""Command line. Exit codes: 0 pass, 1 the app got worse, 2 could not run."""
import argparse
import json
import sys
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path

from . import agreement, fake_app, gate, report, ui
from .client import AppUnreachable, collect, load_run
from .judge import DEFAULT_MODELS, Judge
from .metrics import score
from .questions import QuestionFileError, fingerprint, load_questions
from .ui.export import export

ROOT = Path(__file__).resolve().parent.parent
FAKE_QUESTIONS, FAKE_BASELINE = ROOT / "questions/fake.jsonl", ROOT / "baselines/fake.json"
APP_QUESTIONS, APP_BASELINE = ROOT / "questions/doc_assistant.jsonl", ROOT / "baselines/doc_assistant.json"
CONFIGS = ["keyword", "vector", "hybrid"]


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="python -m llm_eval", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, help):
        c = commands.add_parser(name, help=help)
        c.add_argument("--questions", type=Path, help="question file (default: the one for this app)")
        return c

    def judge_options(c):
        c.add_argument("--judge", choices=list(DEFAULT_MODELS), help="also check claims with an LLM judge")
        c.add_argument("--judge-model", help="use a different judge model")

    run = command("run", "ask every question, score, report, and pass or fail")
    where = run.add_mutually_exclusive_group(required=True)
    where.add_argument("--fake", action="store_true", help="test against the built-in fake app")
    where.add_argument("--url", help="address of a running app, for example http://127.0.0.1:5110")
    run.add_argument("--worse", choices=list(fake_app.WORSE), help="with --fake: break the app on purpose")
    run.add_argument("--configs", nargs="+", choices=CONFIGS, default=CONFIGS)
    run.add_argument("--name", help="folder name under runs/ (default: the time)")
    run.add_argument("--note", default="", help="shown at the top of the report, e.g. 'mock model'")
    judge_options(run)

    rescore = command("score", "score a saved run again without calling the app")
    rescore.add_argument("run", type=Path)
    judge_options(rescore)
    save = command("save-baseline", "make a saved run the one later runs are compared with")
    save.add_argument("run", type=Path)
    sheet = command("label-sheet", "write a CSV of answers for a person to label")
    sheet.add_argument("run", type=Path)
    sheet.add_argument("csv", type=Path)
    sheet.add_argument("--n", type=int, default=40)
    agree = command("agreement", "compare the word check or a judge with human labels")
    agree.add_argument("run", type=Path)
    agree.add_argument("csv", type=Path)
    judge_options(agree)
    serve = commands.add_parser("fake-app", help="run the fake app on its own")
    serve.add_argument("--worse", choices=list(fake_app.WORSE))

    online = commands.add_parser("export", help="write a read-only copy of the results page, to put online")
    online.add_argument("runs", nargs="+", help="names of folders under runs/")
    online.add_argument("--out", type=Path, default=ROOT / "site")

    page = commands.add_parser("ui", help="open the results page, where you also check questions and label answers")
    page.add_argument("--port", type=int, default=5113)
    page.add_argument("--pdfs", type=Path, default=ROOT.parent / "doc-assistant/data/pdfs",
                      help="folder with the source PDFs, for links to the right page")

    args = parser.parse_args(argv)
    if args.command == "run" and args.worse and not args.fake:
        parser.error("--worse only works with --fake")
    return args


def score_rows(questions, rows, judge=None):
    """{config: {question_id: {metric: value}}}"""
    by_id, scores = {q["id"]: q for q in questions}, {}
    for r in rows:
        q = by_id.get(r["question_id"])
        if q is None:
            continue  # the question was removed since the run was collected
        s = score(q, r["response"])
        if judge:
            claims = judge.claims(q["question"], r["response"]) if r["response"] and r["response"]["found"] else None
            s["judge_supported"] = sum(c["supported"] for c in claims) / len(claims) if claims else None
        scores.setdefault(r["config"], {})[q["id"]] = s
    return scores


def costs_of(rows):
    out = {}
    for r in rows:
        out.setdefault(r["config"], {})[r["question_id"]] = (
            r["response"]["usage"]["cost_usd"] if r["response"] else None)
    return out


def make_judge(args):
    if not args.judge:
        return None
    return Judge(args.judge, args.judge_model, ROOT / "runs" / "judge_cache.jsonl")


def report_and_gate(args, meta, rows, run_dir):
    questions = load_questions(args.questions or (FAKE_QUESTIONS if meta["fake"] else APP_QUESTIONS))
    asked = {r["question_id"] for r in rows}
    questions = [q for q in questions if q["id"] in asked]  # new questions have no saved reply yet
    judge = make_judge(args)
    scores = score_rows(questions, rows, judge)
    settings = gate.load_json(ROOT / "gate.json")
    if settings["config"] not in scores:
        settings["config"] = list(scores)[-1]
        print(f"Note: gate.json's search method was not run; judging '{settings['config']}'.", file=sys.stderr)
    config = settings["config"]
    baseline_path = FAKE_BASELINE if meta["fake"] else APP_BASELINE
    baseline = gate.load_json(baseline_path) if baseline_path.exists() else None
    result = gate.check(settings, scores[config], {q["id"]: fingerprint(q) for q in questions},
                        costs_of(rows)[config], meta["fake"], baseline,
                        error_count=sum(r["error"] is not None for r in rows),
                        mock_model=meta["mock_model"])
    text = report.build(meta, questions, rows, scores, result, settings, judge)
    (run_dir / "report.md").write_text(text, "utf-8")
    (run_dir / "scores.json").write_text(json.dumps(
        {"gate": result, "config": config, "judge": judge.name if judge else None, "scores": scores}, indent=1), "utf-8")
    print(text)
    print(f"Saved in {run_dir}")
    print("PASS" if result["passed"] else "FAIL")
    return 0 if result["passed"] else 1


def run(args):
    questions = load_questions(args.questions or (FAKE_QUESTIONS if args.fake else APP_QUESTIONS))
    run_dir = ROOT / "runs" / (args.name or datetime.now().strftime("%Y%m%d-%H%M%S"))
    if run_dir.exists():
        raise FileExistsError(f"{run_dir} already exists; pick another --name")
    with fake_app.running(args.worse) if args.fake else nullcontext(args.url) as url:
        meta, rows = collect(url, questions, args.configs, run_dir, args.note)
    return report_and_gate(args, meta, rows, run_dir)


def save_baseline(args):
    meta, rows = load_run(args.run)
    questions = load_questions(args.questions or (FAKE_QUESTIONS if meta["fake"] else APP_QUESTIONS))
    if any(r["error"] for r in rows):
        raise ValueError("this run has failed requests, so it cannot be a baseline")
    if meta["fake"] not in (None, "normal"):
        raise ValueError("this run is from an app broken on purpose, so it cannot be a baseline")
    path = FAKE_BASELINE if meta["fake"] else APP_BASELINE
    data = gate.make_baseline(meta, {q["id"]: fingerprint(q) for q in questions},
                              score_rows(questions, rows), costs_of(rows))
    path.write_text(json.dumps(data, indent=1), "utf-8")
    print(f"Saved {path}")
    return 0


def label_sheet(args):
    meta, rows = load_run(args.run)
    questions = load_questions(args.questions or (FAKE_QUESTIONS if meta["fake"] else APP_QUESTIONS))
    n = agreement.write_sheet(args.csv, questions, rows, args.n)
    print(f"Wrote {n} answers to {args.csv}. Fill in has_unsupported_claim with yes or no.")
    return 0


def measure_agreement(args):
    meta, rows = load_run(args.run)
    questions = {q["id"]: q for q in load_questions(
        args.questions or (FAKE_QUESTIONS if meta["fake"] else APP_QUESTIONS))}
    labels, judge = agreement.read_labels(args.csv), make_judge(args)
    human, rater, everything = [], [], []
    for r in rows:
        if not (r["response"] and r["response"]["found"] and r["question_id"] in questions):
            continue
        q, reply = questions[r["question_id"]], r["response"]
        if judge:
            claims = judge.claims(q["question"], reply)
            if claims is None:
                continue
            flagged = not all(c["supported"] for c in claims)
        else:
            flagged = score(q, reply)["supported"] < 1
        everything.append(flagged)
        key = (r["question_id"], r["config"], agreement.answer_hash(reply["answer"]))
        if key in labels:
            human.append(labels[key])
            rater.append(flagged)
    if not human:
        raise ValueError(f"no usable labels in {args.csv}: fill in has_unsupported_claim with yes or no")
    if len(human) < len(labels):
        print(f"Skipped {len(labels) - len(human)} label(s): the judge failed, or the answer is not in this run.")
    if meta["fake"]:
        print("These answers come from the FAKE app.")
    result = agreement.measure(human, rater, sum(everything) / len(everything))
    print(agreement.describe(judge.name if judge else "the word-overlap check", result))
    return 0


def serve_fake(args):
    with fake_app.running(args.worse) as url:
        print(f"Fake app at {url}/ask (Ctrl+C to stop)")
        try:
            input()
        except (KeyboardInterrupt, EOFError):
            pass
    return 0


def export_site(args):
    export(ROOT, args.runs, args.out)
    print(f"Saved a read-only copy in {args.out}")


def serve_ui(args):
    server = ui.make_server(ROOT, args.pdfs if args.pdfs.is_dir() else None, args.port)
    print(f"Results page at http://127.0.0.1:{args.port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def rescore(args):
    return report_and_gate(args, *load_run(args.run), args.run)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args(argv)
    action = {"run": run, "score": rescore, "save-baseline": save_baseline, "label-sheet": label_sheet,
              "agreement": measure_agreement, "fake-app": serve_fake,
              "ui": serve_ui, "export": export_site}[args.command]
    try:
        return action(args)
    except (AppUnreachable, QuestionFileError, gate.CannotCompare, OSError, ValueError) as error:
        print(f"Could not run: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
