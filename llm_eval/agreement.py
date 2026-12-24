"""Compare an automatic check with human labels.

The question asked of both: does this answer contain any unsupported claim?
"""
import csv
import hashlib
import random

import numpy as np

from .stats import SEED, cohens_kappa, corrected_rate, wilson_interval

COLUMNS = ["question_id", "config", "answer_hash", "question", "answer", "passages", "has_unsupported_claim"]


def answer_hash(answer):
    return hashlib.sha256(answer.encode()).hexdigest()[:12]


def write_sheet(path, questions, rows, n=40):
    """A random sample to label. It never shows the automatic verdict, so the
    person is not influenced by it."""
    text = {q["id"]: q["question"] for q in questions}
    answered = [r for r in rows if r["response"] and r["response"]["found"] and r["question_id"] in text]
    sample = random.Random(SEED).sample(answered, min(n, len(answered)))
    with open(path, "x", newline="", encoding="utf-8-sig") as out:  # "x": never overwrite labels
        writer = csv.writer(out)
        writer.writerow(COLUMNS)
        for r in sample:
            reply = r["response"]
            passages = "\n\n".join(f"[{p['doc_id']} p.{p['page']}] {p['text']}" for p in reply["retrieved"])
            shown = [text[r["question_id"]], reply["answer"], passages]
            # A leading space stops a spreadsheet from running "=..." as a formula.
            shown = [" " + s if s[:1] in "=+-@" else s for s in shown]
            writer.writerow([r["question_id"], r["config"], answer_hash(reply["answer"]), *shown, ""])
    return len(sample)


def read_labels(path):
    """{(question_id, config, answer_hash): True if unsupported}. Blanks are skipped."""
    labels = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for number, row in enumerate(csv.DictReader(f), 2):
            value = (row["has_unsupported_claim"] or "").strip().lower()
            if value in ("yes", "no"):
                labels[row["question_id"], row["config"], row["answer_hash"]] = value == "yes"
            elif value:
                raise ValueError(f"{path} row {number}: write yes or no, not '{value}'")
    return labels


def measure(human, rater, raw_rate):
    """human and rater are lists of bools; True means 'has an unsupported claim'."""
    n = len(human)
    rater_on_bad = [r for h, r in zip(human, rater, strict=True) if h]
    rater_on_good = [not r for h, r in zip(human, rater) if not h]
    sensitivity = np.mean(rater_on_bad) if rater_on_bad else float("nan")
    specificity = np.mean(rater_on_good) if rater_on_good else float("nan")
    rng = np.random.default_rng(SEED)
    h, r = np.array(human), np.array(rater)
    kappas = [cohens_kappa(h[i], r[i]) for i in rng.integers(0, n, size=(2000, n))]
    kappas = [k for k in kappas if not np.isnan(k)]
    return {
        "n": n, "bad": len(rater_on_bad), "good": len(rater_on_good),
        "accuracy": float(np.mean(h == r)),
        "sensitivity": float(sensitivity), "sens_ci": wilson_interval(sum(rater_on_bad), len(rater_on_bad)),
        "specificity": float(specificity), "spec_ci": wilson_interval(sum(rater_on_good), len(rater_on_good)),
        "kappa": cohens_kappa(human, rater),
        "kappa_ci": tuple(np.percentile(kappas, [2.5, 97.5])) if kappas else (float("nan"),) * 2,
        "raw_rate": raw_rate, "corrected_rate": corrected_rate(raw_rate, sensitivity, specificity),
    }


def describe(name, m):
    def pct(value, ci=None):
        if np.isnan(value):
            return "cannot be measured (no such labels)"
        return f"{value:.0%}" + (f" [{ci[0]:.0%}, {ci[1]:.0%}]" if ci else "")

    kappa = ("cannot be measured (every label is the same)" if np.isnan(m["kappa"])
             else f"{m['kappa']:.2f} [{m['kappa_ci'][0]:.2f}, {m['kappa_ci'][1]:.2f}]")
    lines = [
        f"# Agreement of {name} with human labels", "",
        f"- Labelled answers: {m['n']} ({m['bad']} with an unsupported claim, {m['good']} without)",
        f"- Same verdict as the person: {pct(m['accuracy'])}",
        f"- Cohen's kappa (agreement beyond chance): {kappa}",
        f"- Bad answers it caught (sensitivity): {pct(m['sensitivity'], m['sens_ci'])}",
        f"- Good answers it cleared (specificity): {pct(m['specificity'], m['spec_ci'])}",
        f"- Share of all answers it flags: {pct(m['raw_rate'])}; corrected for its errors: "
        f"{pct(m['corrected_rate']) if not np.isnan(m['corrected_rate']) else 'cannot be estimated'}",
    ]
    if min(m["bad"], m["good"]) < 10:
        lines.append("- Treat this as a rough look: at least 10 labels of each kind are needed, more is better.")
    return "\n".join(lines) + "\n"
