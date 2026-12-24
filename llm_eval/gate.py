"""Decide pass or fail against a saved baseline. Settings live in gate.json."""
import json
from pathlib import Path

import numpy as np

from .stats import bootstrap_interval, holm, sign_flip_p


class CannotCompare(RuntimeError):
    pass


def make_baseline(meta, fingerprints, scores, costs):
    return {"fake": meta["fake"], "url": meta["url"], "note": meta["note"], "model": meta["model"], "mock_model": meta["mock_model"],
            "collected_at": meta["collected_at"],
            "fingerprints": fingerprints, "scores": scores, "costs": costs}


def load_json(path):
    return json.loads(Path(path).read_text("utf-8"))


def check(settings, scores, fingerprints, costs, fake, baseline=None, error_count=0, mock_model=False):
    """Return {"passed": bool, "failures": [...], "warnings": [...], "rows": [...]}.

    scores is {question_id: {metric: value or None}} for the gated config.
    """
    failures, warnings, rows = [], [], []
    if error_count:
        failures.append(f"{error_count} request(s) failed or broke the contract")
    for metric, floor in settings["floors"].items():
        values = [s[metric] for s in scores.values() if s[metric] is not None]
        if values and np.mean(values) < floor:
            failures.append(f"{metric} is {np.mean(values):.2f}, below the minimum of {floor:.2f}")
    if baseline is None:
        warnings.append("no baseline: only the minimum scores were checked, not regressions")
        return {"passed": not failures, "failures": failures, "warnings": warnings, "rows": rows}

    if bool(baseline["fake"]) != bool(fake):
        raise CannotCompare("the baseline and this run disagree on whether the app is fake")
    if bool(baseline.get("mock_model")) != mock_model:
        raise CannotCompare("one of the baseline and this run used a mock model and the other did not")
    config = settings["config"]
    if config not in baseline["scores"]:
        raise CannotCompare(f"the baseline has no scores for '{config}'")
    old_scores = baseline["scores"][config]
    shared = [q for q in scores
              if q in old_scores and baseline["fingerprints"].get(q) == fingerprints[q]]
    if len(shared) < settings["min_shared_share"] * max(len(scores), len(old_scores)):
        raise CannotCompare(
            f"only {len(shared)} unchanged questions are shared with the baseline; save a new baseline")
    if len(shared) < max(len(scores), len(old_scores)):
        warnings.append(f"compared {len(shared)} questions; the rest are new, removed or edited")

    for metric in settings["metrics"]:
        # A question counts only where the metric applied both times. For example,
        # citations are not scored on an answer that was refused in either run.
        pairs = [(old_scores[q][metric], scores[q][metric]) for q in shared
                 if old_scores[q][metric] is not None and scores[q][metric] is not None]
        if not pairs:
            warnings.append(f"{metric}: no question could be compared")
            continue
        diffs = [new - old for old, new in pairs]
        low, high = bootstrap_interval(diffs)
        rows.append({"metric": metric, "n": len(diffs), "old": float(np.mean([o for o, _ in pairs])),
                     "new": float(np.mean([n for _, n in pairs])), "diff": float(np.mean(diffs)),
                     "low": low, "high": high, "p": sign_flip_p(diffs, "less"),
                     "newly_worse": sum(d < 0 for d in diffs)})

    for row, p in zip(rows, holm([r["p"] for r in rows])):
        row["p"] = p
        drop, name = -row["diff"], row["metric"]
        change = f"{name} fell from {row['old']:.2f} to {row['new']:.2f}"
        row["result"] = "FAIL"
        if name in settings["zero_tolerance"] and row["newly_worse"]:
            failures.append(f"{change} (no new failures are allowed here)")
        elif drop >= settings["large_drop"]:
            failures.append(f"{change} (a drop of {settings['large_drop']:.2f} or more always fails)")
        elif drop >= settings["margin"] and p < settings["alpha"]:
            failures.append(f"{change} (unlikely to be noise, p = {p:.3f})")
        elif drop >= settings["margin"]:
            row["result"] = "watch"
            warnings.append(f"{change}, but this could be noise (p = {p:.3f})")
        else:
            row["result"] = "ok"

    old_cost = [baseline["costs"][config][q] for q in shared if baseline["costs"][config].get(q) is not None]
    new_cost = [costs[q] for q in shared if costs.get(q) is not None]
    if old_cost and new_cost and np.mean(old_cost) > 0:
        ratio = np.mean(new_cost) / np.mean(old_cost)
        if ratio > settings["max_cost_ratio"]:
            failures.append(f"cost per question is {ratio:.1f} times the baseline")
    return {"passed": not failures, "failures": failures, "warnings": warnings, "rows": rows}
