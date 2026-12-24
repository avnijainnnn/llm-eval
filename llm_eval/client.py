"""Ask the app every question and save the raw replies."""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


class AppUnreachable(RuntimeError):
    pass


def contract_problem(r):
    """Return what is wrong with a reply, or None if it follows the contract."""
    number = (int, float)
    shapes = {"answer": str, "found": bool, "citations": list, "retrieved": list,
              "usage": dict, "latency_ms": number}
    parts = {
        "citations": {"doc_id": str, "page": int, "quote": str},
        "retrieved": {"doc_id": str, "page": int, "text": str, "score": number},
    }
    if not isinstance(r, dict):
        return "reply is not a JSON object"
    for key, kind in shapes.items():
        if not isinstance(r.get(key), kind):
            return f"'{key}' is missing or has the wrong type"
    for name, fields in parts.items():
        for item in r[name]:
            for key, kind in fields.items():
                if not isinstance(item, dict) or not isinstance(item.get(key), kind):
                    return f"an item in '{name}' has a missing or wrong '{key}'"
    for key in ("input_tokens", "output_tokens", "cost_usd"):
        if not isinstance(r["usage"].get(key), number):
            return f"'usage.{key}' is missing or has the wrong type"
    return None


def ask(url, question, config, timeout=400):  # hosted reasoning models can be slow
    """One request. Returns (reply or None, error or None, headers)."""
    body = json.dumps({"question": question, "config": config}).encode()
    request = urllib.request.Request(url.rstrip("/") + "/ask", body,
                                     {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            reply, headers = json.loads(r.read()), r.headers
    except urllib.error.HTTPError as error:
        return None, f"HTTP {error.code}: {error.read(300).decode('utf-8', 'replace')}", error.headers
    except urllib.error.URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):
            raise AppUnreachable(f"nothing is listening at {url}") from error
        return None, f"request failed: {error.reason}", {}
    except (OSError, json.JSONDecodeError) as error:
        return None, f"request failed: {error}", {}
    problem = contract_problem(reply)
    return (None, f"reply breaks the contract: {problem}", headers) if problem else (reply, None, headers)


def health(url):
    """What the app says about itself, if it has a /health page. Optional."""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=10) as r:
            reply = json.loads(r.read())
        return reply if isinstance(reply, dict) else {}
    except (OSError, ValueError):
        return {}


def collect(url, questions, configs, run_dir, note=""):
    """Ask everything, writing each reply as it arrives so a crash loses little."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=False)
    rows, fake, about = [], None, health(url)
    with open(run_dir / "responses.jsonl", "w", encoding="utf-8") as out:
        for config in configs:
            for q in questions:
                start = time.perf_counter()
                reply, error, headers = ask(url, q["question"], config)
                fake = fake or headers.get("X-Fake-App")
                row = {"question_id": q["id"], "config": config, "response": reply, "error": error,
                       "wall_ms": round((time.perf_counter() - start) * 1000)}
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                rows.append(row)
                if len(rows) == 5 and all(r["error"] for r in rows):
                    raise AppUnreachable(f"the first 5 requests to {url} all failed ({error}). "
                                         "Is this the right address?")
    meta = {"url": url, "fake": fake, "note": note, "model": about.get("model"),
            "mock_model": bool(about.get("is_mock")), "configs": configs,
            "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2), "utf-8")
    return meta, rows


def load_run(run_dir):
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "meta.json").read_text("utf-8"))
    lines = (run_dir / "responses.jsonl").read_text("utf-8").split("\n")
    return meta, [json.loads(line) for line in lines if line]
