"""A local web page for reading results, checking questions and labelling answers.

It uses only Python's standard library, listens on this computer only, and
stores everything in the same files the commands use."""
import csv
import json
import os
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import unquote

import numpy as np

from .. import agreement, report
from ..client import load_run
from ..metrics import METRICS
from ..questions import UNCHECKED, load_questions, needed_pages
from ..stats import mean_interval

HERE = Path(__file__).parent
STATIC = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}
JUDGE_MEANING = "share of claims an LLM judge found backed by the retrieved text (not part of pass or fail)"


class Site:
    """Reads and writes the project's files. Knows nothing about HTTP."""

    def __init__(self, root, pdfs=None):
        self.root, self.pdfs, self.lock = Path(root), pdfs and Path(pdfs), Lock()
        self.app_questions = self.root / "questions/doc_assistant.jsonl"

    def run_dir(self, name):
        """Only a finished run that is really in the list, so a name can never reach another folder."""
        found = [p.parent for p in self.root.glob("runs/*/scores.json") if p.parent.name == name]
        if not found:
            raise FileNotFoundError(name)
        return found[0]

    def runs(self):
        out = []
        for path in self.root.glob("runs/*/scores.json"):
            meta = json.loads((path.parent / "meta.json").read_text("utf-8"))
            out.append({"name": path.parent.name, "kind": kind(meta), "model": meta["model"],
                        "collected_at": meta["collected_at"], "configs": meta["configs"],
                        "passed": json.loads(path.read_text("utf-8"))["gate"]["passed"]})
        return sorted(out, key=lambda r: r["collected_at"], reverse=True)

    def questions_for(self, meta):
        return load_questions(self.root / "questions/fake.jsonl" if meta["fake"] else self.app_questions)

    def run(self, name):
        folder = self.run_dir(name)
        meta, rows = load_run(folder)
        saved = json.loads((folder / "scores.json").read_text("utf-8"))
        scores, configs = saved["scores"], list(saved["scores"])
        config = saved.get("config") or ("hybrid" if "hybrid" in configs else configs[-1])
        replies = {(r["question_id"], r["config"]): r for r in rows}
        questions = [q for q in self.questions_for(meta) if q["id"] in scores[config]]
        return {
            "name": name, "kind": kind(meta), "meta": meta, "gate": saved["gate"], "config": config,
            "configs": configs, "metrics": metric_rows(scores),
            "compared": report.comparison_rows(scores, configs) if len(configs) > 1 else [],
            "usage": report.usage_rows(rows, configs),
            "unchecked": report.review_counts(questions)[UNCHECKED],
            "questions": [{**q, "replies": {
                c: {"reply": replies[q["id"], c]["response"], "error": replies[q["id"], c]["error"],
                    "scores": scores[c][q["id"]]} for c in configs if q["id"] in scores[c]}} for q in questions],
        }

    def questions(self):
        """The real app's questions, with the text of each source page where a saved run has it."""
        text = {}
        for r in self.runs():
            if r["kind"] != "fake":
                for row in load_run(self.root / "runs" / r["name"])[1]:
                    for p in (row["response"] or {}).get("retrieved", []):
                        text.setdefault((p["doc_id"], p["page"]), {})[p["text"]] = None
        questions = load_questions(self.app_questions)
        for q in questions:
            pages = sorted({page for options in needed_pages(q) for page in options})
            q["pages"] = [{"doc_id": d, "page": n, "text": list(text.get((d, n), {}))} for d, n in pages]
        pdfs = sorted(p.stem for p in self.pdfs.glob("*.pdf")) if self.pdfs else []
        return {"questions": questions, "unchecked": UNCHECKED, "pdfs": pdfs}

    def review(self, id, correct, problem=""):
        """Change one line of the question file and leave every other line as it was."""
        with self.lock:
            lines = self.app_questions.read_text("utf-8").splitlines()
            for i, line in enumerate(lines):
                q = json.loads(line) if line.strip() else {}
                if q.get("id") == id:
                    q["review_status"] = f"checked {date.today()}" if correct else UNCHECKED
                    q.pop("problem", None)
                    if problem.strip() and not correct:
                        q["problem"] = problem.strip()
                    lines[i] = json.dumps(q, ensure_ascii=False)
                    replace_file(self.app_questions, "\n".join(lines) + "\n")
                    return {"review_status": q["review_status"], "problem": q.get("problem")}
        raise ValueError(f"no question has the id {id}")

    def labels(self, name):
        """The answers to label. The automatic verdicts stay hidden until all are labelled."""
        folder = self.run_dir(name)
        with self.lock:
            rows = self.sheet(folder)
        items = [{"question": r["question"], "answer": r["answer"], "passages": r["passages"],
                  "label": r["has_unsupported_claim"]} for r in rows]
        done = sum(bool(r["label"]) for r in items)
        return {"items": items, "total": len(items), "done": done,
                "agreement": self.agreement(folder) if items and done == len(items) else None}

    def sheet(self, folder):
        path = folder / "labels.csv"
        if not path.exists():
            meta, rows = load_run(folder)
            agreement.write_sheet(path, self.questions_for(meta), rows)
        with open(path, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def label(self, name, number, unsupported):
        folder = self.run_dir(name)
        with self.lock:
            rows = self.sheet(folder)
            if not 0 <= number < len(rows):
                raise ValueError("no such answer")
            rows[number]["has_unsupported_claim"] = "yes" if unsupported else "no"
            temporary = folder / "labels.tmp"
            with open(temporary, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, agreement.COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            os.replace(temporary, folder / "labels.csv")
        return {"saved": True}

    def agreement(self, folder):
        """One text per automatic check, from the scores already saved."""
        scores = json.loads((folder / "scores.json").read_text("utf-8"))["scores"]
        labels, out = agreement.read_labels(folder / "labels.csv"), []
        for metric, name in (("supported", "the word-overlap check"), ("judge_supported", "the LLM judge")):
            human, rater, everything = [], [], []
            for r in load_run(folder)[1]:
                value = scores.get(r["config"], {}).get(r["question_id"], {}).get(metric)
                if value is None or not (r["response"] and r["response"]["found"]):
                    continue
                everything.append(value < 1)
                key = r["question_id"], r["config"], agreement.answer_hash(r["response"]["answer"])
                if key in labels:
                    human.append(labels[key])
                    rater.append(value < 1)
            if human:
                out.append(agreement.describe(name, agreement.measure(human, rater, float(np.mean(everything)))))
        return out


def kind(meta):
    return "fake" if meta["fake"] else "mock" if meta["mock_model"] else "real"


def metric_rows(scores):
    out = []
    for name, meaning in {**METRICS, "judge_supported": JUDGE_MEANING}.items():
        values = {}
        for config, by_question in scores.items():
            got = [s[name] for s in by_question.values() if s.get(name) is not None]
            if got:
                low, high = mean_interval(got)
                values[config] = {"mean": float(np.mean(got)), "low": float(low), "high": float(high), "n": len(got)}
        if values:
            out.append({"name": name, "meaning": meaning, "values": values})
    return out


def replace_file(path, text):
    """Write beside the file, then swap, so a crash cannot leave half a file."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, "utf-8", newline="\n")
    os.replace(temporary, path)


def make_server(root, pdfs=None, port=5113):
    site = Site(root, pdfs)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.answer(self.get)

        def do_POST(self):
            self.answer(self.post)

        def answer(self, action):
            here = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            if self.headers.get("Host") not in here:  # stops another site pointing its name at this computer
                return self.send(403, {"error": "open this page at its 127.0.0.1 address"})
            try:
                action(unquote(self.path.split("?")[0]), here)
            except FileNotFoundError:
                self.send(404, {"error": "not found"})
            except (ValueError, TypeError, KeyError) as error:
                self.send(400, {"error": str(error)})
            except OSError as error:
                self.send(500, {"error": f"could not save or read a file: {error}"})

        def get(self, path, here):
            if path in STATIC:
                name, mime = STATIC[path]
                self.send(200, (HERE / name).read_bytes(), mime + "; charset=utf-8")
            elif path == "/api/runs":
                self.send(200, site.runs())
            elif path == "/api/questions":
                self.send(200, site.questions())
            elif path.startswith("/api/run/"):
                self.send(200, site.run(path.removeprefix("/api/run/")))
            elif path.startswith("/api/labels/"):
                self.send(200, site.labels(path.removeprefix("/api/labels/")))
            elif site.pdfs and path in {f"/pdf/{p.name}" for p in site.pdfs.glob("*.pdf")}:
                self.send(200, (site.pdfs / path.removeprefix("/pdf/")).read_bytes(), "application/pdf")
            else:
                raise FileNotFoundError

        def post(self, path, here):
            origin = self.headers.get("Origin")
            if (origin and origin.removeprefix("http://") not in here) \
                    or self.headers.get("Content-Type") != "application/json":
                return self.send(403, {"error": "changes are only accepted from this page"})
            body = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 100_000)))
            if path == "/api/review":
                self.send(200, site.review(body["id"], body["correct"] is True, body.get("problem", "")))
            elif path.startswith("/api/labels/"):
                self.send(200, site.label(path.removeprefix("/api/labels/"), body["number"],
                                          body["unsupported"] is True))
            else:
                raise FileNotFoundError

        def send(self, status, body, mime="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = os.name != "nt"  # on Windows this would let two programs share the port

    return Server(("127.0.0.1", port), Handler)
