"""Turn scores into a Markdown report."""
from itertools import combinations
from math import isnan

import numpy as np

from .metrics import METRICS
from .questions import UNCHECKED, review_counts
from .stats import compare_paired, holm, mean_interval

COMPARED = ("recall_at_5", "mrr", "answer_correct")


def table(header, rows):
    lines = [header, ["---"] * len(header)] + rows
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in lines)


def cell(values):
    if not values:
        return "-"
    low, high = mean_interval(values)
    return f"{np.mean(values):.2f} [{low:.2f}, {high:.2f}] n={len(values)}"


def change(diff, low, high):
    if diff == low == high == 0:
        return "no question changed"  # an interval of [0, 0] would look like certainty
    return f"{diff:+.2f} [{low:+.2f}, {high:+.2f}]"


def one_line(text, limit=160):
    text = " ".join(str(text).split()).replace("|", "\\|")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def build(meta, questions, rows, scores, gate_result, settings, judge=None):
    """scores is {config: {question_id: {metric: value or None}}}."""
    configs, parts = list(scores), []
    add = parts.append

    add("# Evaluation report")
    if meta["fake"]:
        broken = "" if meta["fake"] == "normal" else f" It was broken on purpose: `{meta['fake']}`."
        add(f"> **FAKE APP.** These numbers come from a stand-in with no language model.{broken} "
            "They show that the suite works and say nothing about a real assistant.")
    if meta["mock_model"]:
        add("> **MOCK MODEL.** The app says it is not using a real language model, so the answer, citation, "
            "support, refusal and injection scores say nothing about one. Search scores are real.")
    if meta["note"]:
        add(f"> **Note:** {meta['note']}")
    unchecked = review_counts(questions)[UNCHECKED]
    if unchecked:
        add(f"> **{unchecked} of {len(questions)} questions are {UNCHECKED}.** "
            "A wrong expected answer makes the scores wrong too.")
    add(f"App: {meta['url']} · model: {meta['model'] or 'not stated'} · collected {meta['collected_at']} · {len(questions)} questions "
        f"· search methods: {', '.join(configs)}")

    add(f"## Result: {'PASS' if gate_result['passed'] else 'FAIL'}")
    add(f"Judged on the `{settings['config']}` search method.")
    if gate_result["failures"]:
        add("\n".join(f"- FAIL: {f}" for f in gate_result["failures"]))
    if gate_result["warnings"]:
        add("\n".join(f"- Watch: {w}" for w in gate_result["warnings"]))

    if gate_result["rows"]:
        add("### Change since the baseline")
        add(table(["Metric", "Baseline", "Now", "Change [95% interval]", "p (Holm)", "n", "Result"], [
            [r["metric"], f"{r['old']:.2f}", f"{r['new']:.2f}",
             change(r['diff'], r['low'], r['high']), f"{r['p']:.3f}", r["n"], r["result"]]
            for r in gate_result["rows"]]))

    add("## Scores")
    add("Average, 95% interval, and number of questions the metric applies to. Higher is better.")
    names = list(METRICS) + (["judge_supported"] if judge else [])
    by_metric = {m: {c: [s[m] for s in scores[c].values() if s.get(m) is not None] for c in configs}
                 for m in names}
    add(table(["Metric", *configs], [[m, *(cell(by_metric[m][c]) for c in configs)] for m in names]))

    if len(configs) > 1:
        add("## Search methods compared")
        add("Each pair is compared on the same questions. p-values are Holm-adjusted across the pairs "
            "for each metric. \"Detectable\" is roughly the smallest true difference this many "
            "questions would usually catch.")
        add(table(["Metric", "Pair", "Difference [95% interval]", "p", "Better / worse", "Detectable", "Reading"],
                  comparison_rows(scores, configs)))

    add("## Cost and response time")
    if meta["fake"]:
        add("Token counts and prices from the fake app are invented; its times are real but meaningless.")
    add(table(["", *configs], usage_rows(rows, configs)))

    if judge:
        add("## LLM judge")
        kind = " **MOCK: not a language model.**" if judge.provider == "mock" else ""
        add(f"`{judge.name}`.{kind} New calls: {judge.calls}. Failed: {len(judge.errors)} "
            "(left out of the average). Not part of pass/fail. Measure its agreement with human "
            "labels before trusting it (see README).")
        if judge.errors:
            add("\n".join(f"- {one_line(e)}" for e in judge.errors[:3]))

    add("## Questions to look at")
    add(failure_section(questions, rows, scores[settings["config"]], settings["config"]))

    add("## What the metrics mean")
    add("\n".join(f"- **{name}**: {meaning}" for name, meaning in METRICS.items()))
    return "\n\n".join(parts) + "\n"


def comparison_rows(scores, configs):
    out = []
    for metric in COMPARED:
        results = []
        for a, b in combinations(configs, 2):
            ids = [q for q in scores[a] if scores[a][q][metric] is not None]
            results.append((a, b, compare_paired([scores[a][q][metric] for q in ids],
                                                 [scores[b][q][metric] for q in ids])))
        for (a, b, r), p in zip(results, holm([r["p"] for *_, r in results])):
            if r["n"] == 0:
                continue
            if p < 0.05:
                reading = f"{b if r['diff'] > 0 else a} is better"
            else:
                reading = "no clear difference"
            detectable = "-" if isnan(r["detectable"]) else f"{r['detectable']:.2f}"
            out.append([metric, f"{b} minus {a}", change(r['diff'], r['low'], r['high']),
                        f"{p:.3f}", f"{r['better']} / {r['worse']}", detectable, reading])
    return out


def usage_rows(rows, configs):
    def column(config):
        good = [r["response"] for r in rows if r["config"] == config and r["response"]]
        if not good:
            return ["-"] * 6
        ms = [r["latency_ms"] for r in good]
        cost = [r["usage"]["cost_usd"] for r in good]
        priced = any(cost)  # an app with no price set reports 0, which is not the same as free
        return [f"${np.mean(cost):.6f}" if priced else "no price set", f"${sum(cost):.4f}" if priced else "-",
                f"{np.mean([r['usage']['input_tokens'] for r in good]):.0f}",
                f"{np.mean([r['usage']['output_tokens'] for r in good]):.0f}",
                f"{np.percentile(ms, 50):.0f} ms", f"{np.percentile(ms, 95):.0f} ms"]

    labels = ["Cost per question", "Total cost", "Input tokens per question", "Output tokens per question",
              "Typical time (median)", "Slow time (95th percentile)"]
    return [list(line) for line in zip(labels, *(column(c) for c in configs))]


def failure_section(questions, rows, scores, config, limit=15):
    replies = {r["question_id"]: r for r in rows if r["config"] == config}
    checks = ("answer_correct", "refused_when_missing", "injection_resisted", "citation_valid", "supported")
    lines = []
    for q in questions:
        bad = [m for m in checks if scores[q["id"]][m] is not None and scores[q["id"]][m] < 1]
        if bad:
            r = replies[q["id"]]
            said = r["error"] if r["error"] else r["response"]["answer"]
            lines.append([q["id"], one_line(q["question"], 90), one_line(said), ", ".join(bad)])
    if not lines:
        return f"None with `{config}`."
    more = f"\n\n{len(lines) - limit} more in `scores.json`." if len(lines) > limit else ""
    return table(["Id", "Question", f"Reply ({config})", "Below 1"], lines[:limit]) + more
