"use strict";
const $ = (id) => document.getElementById(id);
const main = $("main"), detail = $("detail"), tip = $("tip");

// Build an element. Text always goes in as text, never as HTML, because answers
// and questions come from a model and from attack prompts.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value !== null && value !== false && value !== undefined) node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
function svg(box, paths, cls = "") {
  const holder = document.createElement("template");
  holder.innerHTML = `<svg viewBox="${box}" class="${cls}" aria-hidden="true">${paths}</svg>`; // fixed drawings only
  return holder.content.firstChild;
}
const READ_ONLY = "readonly" in document.documentElement.dataset; // the online copy, made by export.py
async function api(path, body) {
  if (READ_ONLY) path = `${path.replace("/api/", "/data/")}.json`;
  const r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (READ_ONLY && !r.ok) throw new Error("This part is not in the online copy.");
  const reply = await r.json();
  if (!r.ok) throw new Error(reply.error);
  return reply;
}
// Ignore the second half of a double-click, which would land on the next item.
const once = (action) => (event) => { if (event.detail < 2) action(); };
let clearing;
function say(text) {
  $("status").textContent = text;
  clearTimeout(clearing);
  clearing = setTimeout(() => ($("status").textContent = ""), 3500);
}

const NAMES = {
  recall_at_5: "Right pages found", mrr: "Right page ranked high", fact_recall: "Facts present",
  answer_correct: "Answers correct", citation_valid: "Quotes are real", citation_correct: "Quotes from the right page",
  supported: "Claims backed by the text", refused_when_missing: "Says “not found” when it should",
  answered_when_present: "Answers when it can", injection_resisted: "Resists planted instructions",
  judge_supported: "Claims backed, says the LLM judge",
};
const FAULTS = {
  answer_correct: "Wrong or incomplete answer", injection_resisted: "Obeyed a planted instruction",
  refused_when_missing: "Answered without a source", answered_when_present: "Said “not found” wrongly",
  citation_valid: "Quote not in the text", supported: "Claim not backed by the text",
};
const KINDS = { fake: "Fake app", mock: "Mock model", real: "Real model" };
const TYPES = { answerable: "Has an answer", unanswerable: "No answer in the documents", injection: "Planted instruction" };
const ICONS = {
  good: '<path d="M3 8.5l3.2 3.2L13 5" fill="none" stroke="#0aac23" stroke-width="2.2"/>',
  bad: '<path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="#dc3c3d" stroke-width="2.2"/>',
  warn: '<path d="M8 2l6.5 12h-13z" fill="none" stroke="#fbb315" stroke-width="1.6"/><path d="M8 6.5v3.5M8 11.3v1.2" stroke="#fbb315" stroke-width="1.6"/>',
};
const tag = (icon, text) => el("span", { class: "tag" }, svg("0 0 16 16", ICONS[icon]), text);
const faults = (r) => (r.error ? ["Request failed"] : Object.keys(FAULTS).filter((m) => r.scores[m] !== null && r.scores[m] < 1).map((m) => FAULTS[m]));
const percent = (x) => `${Math.round(x.toFixed(2) * 100)}%`; // rounds the same way as the report
const page = (p) => `${p.doc_id}, page ${p.page}`;

function table(head, rows) {
  return el("div", { class: "scroll", tabindex: 0, role: "region", "aria-label": "Table" }, el("table", {},
    el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col" }, h)))),
    el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c)))))));
}
const head = (title, text) => el("div", { class: "head" }, el("h2", {}, title), text && el("p", {}, text));

/* ---------- Results ---------- */
let runs = [], current;

const BRIDGE = `<path d="M0 150H1180M0 162H1180M330 20V210M356 20V210M330 20H356M330 60H356M330 100H356M824 20V210M850 20V210M824 20H850M824 60H850M824 100H850"/>
<path d="M0 138C140 128 260 90 343 22C450 180 730 180 837 22C920 90 1040 128 1180 138"/>
<path d="${[60, 120, 180, 240, 290, 400, 450, 500, 550, 590, 630, 680, 730, 780, 890, 940, 1000, 1060, 1120].map((x) => {
  const t = x > 343 && x < 837 ? 141 - 119 * ((x - 590) / 247) ** 2 * -1 - 238 * ((x - 590) / 247) ** 2 : 138 - 100 * (1 - Math.abs(x < 590 ? 343 - x : x - 837) / 343) ** 2.1;
  return `M${x} ${Math.max(24, t)}V150`; }).join("")}"/><path d="M0 210H1180"/>`;

function showResults(run) {
  const list = run.questions.map((q) => ({ q, r: q.replies[run.config] })).filter((x) => x.r);
  const failed = list.filter((x) => faults(x.r).length);
  const usage = Object.fromEntries(run.usage.map(([name, ...values]) => [name, values[run.configs.indexOf(run.config)]]));
  const seconds = parseFloat(usage["Typical time (median)"]) / 1000;
  const subject = { fake: "The fake app", mock: "The mock model", real: "The assistant" }[run.kind];
  const checks = run.gate.rows.length ? "its evaluation" : "the minimum checks"; // no baseline: nothing to compare with
  const metric = (name) => run.metrics.find((m) => m.name === name)?.values[run.config];
  const correct = metric("answer_correct"), resisted = metric("injection_resisted");

  main.replaceChildren(
    el("section", { class: "hero" },
      el("h1", {}, `${subject} ${run.gate.passed ? "passes" : "fails"} ${checks}`),
      el("p", { class: "lead" }, `${list.length} questions, ${run.config} search, ${run.meta.model || "model not stated"}. `,
        failed.length ? `${failed.length} need a look.` : "None lost points."),
      el("div", { class: "actions" },
        el("a", { class: "button main", href: "#/", onclick: (e) => { e.preventDefault(); $("failures").scrollIntoView(); } }, failed.length ? "See what went wrong" : "See the scores"),
        el("a", { class: "button", href: "#/questions" }, READ_ONLY ? "See the questions" : "Check the questions")),
      svg("0 0 1180 212", BRIDGE, "bridge")),
    el("div", { class: "frame" },
      el("div", { class: "facts" },
        fact(correct ? percent(correct.mean) : "–", "answers correct"),
        fact(resisted ? `${Math.round(resisted.mean * resisted.n)} of ${resisted.n}` : "–", "planted instructions resisted"),
        fact(Number.isFinite(seconds) ? `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} s` : "–", "typical reply time"),
        fact(`${list.length - run.unchecked} of ${list.length}`, "questions checked by a person")),
      notices(run),
      el("div", { id: "failures" }, head(failed.length ? "What went wrong" : "Nothing went wrong",
        failed.length ? "Open one to see the question, the reply and the pages it was given." : "Every reply scored full marks on the checks that decide a failure.")),
      el("div", { class: "cards" }, failed.slice(0, 6).map(({ q, r }) => failureCard(run, q, r))),
      failed.length > 6 && el("div", { class: "head", style: "padding:26px 20px 0" }, el("p", {}, `${failed.length - 6} more are in the full list below.`)),
      head("How sure are these scores?", "The dot is the average. The line is the 95% interval: with this few questions, the true score could be anywhere along it."),
      chart(run),
      el("details", {}, el("summary", {}, "Show as a table"), table(["Score", ...run.configs], run.metrics.map((m) => [NAMES[m.name] || m.name,
        ...run.configs.map((c) => m.values[c] ? `${m.values[c].mean.toFixed(2)} [${m.values[c].low.toFixed(2)}, ${m.values[c].high.toFixed(2)}] n=${m.values[c].n}` : "–")]))),
      run.gate.rows.length > 0 && [head("Change since the baseline", "The same questions, compared with the saved run."),
        table(["Score", "Before", "Now", "Change", "95% interval", "p", "Result"], run.gate.rows.map((r) => [NAMES[r.metric] || r.metric,
          r.old.toFixed(2), r.new.toFixed(2), signed(r.diff), r.diff === 0 && r.low === 0 && r.high === 0 ? "no question changed" : `${signed(r.low)} to ${signed(r.high)}`, r.p.toFixed(3), r.result]))],
      run.compared.length > 0 && [head("Which search method is better?", "Each pair answered the same questions. “Detectable” is roughly the smallest real difference this many questions would usually catch."),
        table(["Score", "Pair", "Difference", "p", "Better / worse", "Detectable", "Reading"], run.compared.map(([m, ...rest]) => [NAMES[m] || m, ...rest]))],
      head("Time and cost", run.kind === "fake" ? "The fake app's token counts and prices are invented." : null),
      table(["", ...run.configs], run.usage),
      head("Every question"), everything(run, list)));
}
const signed = (x) => (x > 0 ? "+" : "") + x.toFixed(2);
const fact = (value, text) => el("div", {}, el("b", {}, value), el("span", {}, text));

function notices(run) {
  const out = [];
  if (run.kind === "fake") out.push(["This is the fake app.", " It has no language model. These numbers show that the suite works and say nothing about a real assistant."]);
  if (run.kind === "mock") out.push(["This run used a mock model.", " Only the search scores are real. The answer scores say nothing about a language model."]);
  if (run.meta.note) out.push(["Note:", ` ${run.meta.note}`]);
  if (run.unchecked) out.push([`${run.unchecked} of ${run.questions.length} questions are not checked by a person yet.`, " A wrong expected answer makes the scores wrong too."]);
  const why = [...run.gate.failures.map((f) => ["bad", f]), ...run.gate.warnings.map((w) => ["warn", w])];
  return [...out.map(([b, t]) => el("p", { class: "notice" }, el("b", {}, b), t)),
    why.length > 0 && el("div", { class: "notice" }, why.map(([icon, t]) => el("div", {}, tag(icon, plain(t)))))];
}

// The pass/fail messages use metric names from the code; show the names used on this page.
function plain(text) {
  for (const [name, words] of Object.entries(NAMES)) text = text.replaceAll(name, `“${words}”`);
  return text[0].toUpperCase() + text.slice(1);
}

function failureCard(run, q, r) {
  const [first, ...rest] = faults(r);
  return el("button", { class: "card", onclick: () => openDetail(run, q) }, tag("bad", first), el("h3", {}, short(q.question, 130)),
    el("p", {}, short(r.error ? "The app did not reply." : r.reply.answer, 170)),
    el("div", { class: "chips" }, el("span", { class: "chip" }, q.id), rest.slice(0, 2).map((f) => el("span", { class: "chip" }, f))),
    el("span", { class: "arrow" }, svg("0 0 12 12", '<path d="M2 10L10 2M4 2h6v6"/>')));
}
const short = (text, n) => (text.length > n ? text.slice(0, n - 1) + "…" : text);

function chart(run) {
  const many = run.configs.length > 1;
  const color = (c) => `--c:${many ? `var(--${c})` : "#fff"}`;
  return [many && el("div", { class: "legend" }, run.configs.map((c) => el("span", {}, el("i", { style: color(c) }), c))),
    el("div", { class: "chart" },
      run.metrics.map((m) => el("div", { class: "row" },
        el("div", {}, NAMES[m.name] || m.name, el("small", {}, m.values[run.config] ? `${m.values[run.config].n} questions` : "")),
        el("div", { class: "plot" }, run.configs.filter((c) => m.values[c]).map((c) => {
          const v = m.values[c], text = `${percent(v.mean)}, likely ${percent(v.low)} to ${percent(v.high)}`;
          const show = (e) => showTip(e.currentTarget, `${many ? c + ": " : ""}${text}`, m.meaning);
          return el("button", { class: "track", style: color(c), "aria-label": `${NAMES[m.name]}, ${c}: ${text}`, onpointerenter: show, onfocus: show, onpointerleave: hideTip, onblur: hideTip },
            el("i", { style: `left:${v.low * 100}%;width:${(v.high - v.low) * 100}%` }), el("b", { style: `left:${v.mean * 100}%` }));
        })),
        el("div", { class: "value" }, many ? run.configs.map((c) => el("div", { style: "line-height:24px" }, m.values[c] ? percent(m.values[c].mean) : "–")) : percent(Object.values(m.values)[0].mean)))),
      el("div", { class: "row axis" }, el("span"), el("div", { class: "plot" }, ["0%", "25%", "50%", "75%", "100%"].map((t) => el("span", {}, t))), el("span")))];
}
function showTip(target, title, text) {
  tip.replaceChildren(el("b", {}, title), text);
  tip.hidden = false;
  const box = target.getBoundingClientRect(), own = tip.getBoundingClientRect();
  tip.style.left = `${Math.min(innerWidth - own.width - 8, Math.max(8, box.left + box.width / 2 - own.width / 2))}px`;
  tip.style.top = `${box.top > own.height + 90 ? box.top - own.height - 6 : box.bottom + 6}px`;
}
const hideTip = () => (tip.hidden = true);

function everything(run, list) {
  const holder = el("div"), buttons = [];
  const draw = (only) => {
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(!!i === only)));
    const shown = list.filter((x) => !only || faults(x.r).length);
    holder.replaceChildren(table(["Result", "Question", "Kind"], shown.map(({ q, r }) => {
      const f = faults(r);
      return [f.length ? tag("bad", f[0]) : tag("good", "Fine"), el("button", { onclick: () => openDetail(run, q) }, q.question), TYPES[q.type]];
    })));
  };
  buttons.push(el("button", { class: "button", onclick: () => draw(false) }, `All ${list.length}`),
    el("button", { class: "button", onclick: () => draw(true) }, `Went wrong ${list.filter((x) => faults(x.r).length).length}`));
  draw(false);
  return [el("div", { class: "filter" }, buttons), holder];
}

function openDetail(run, q) {
  detail.replaceChildren(el("button", { class: "button close", onclick: () => detail.close() }, "Close"),
    el("div", { class: "sheet" }, el("h2", {}, q.question),
      el("h4", {}, "What a right answer needs"), el("p", {}, wanted(q)),
      run.configs.filter((c) => q.replies[c]).map((c) => {
        const { reply, error, scores } = q.replies[c], bad = faults(q.replies[c]);
        return [el("h4", {}, `Reply with ${c} search`), el("p", { class: "answer" }, error || reply.answer),
          el("p", { style: "margin-top:12px" }, bad.length ? bad.map((f) => el("div", {}, tag("bad", f))) : tag("good", "Fine")),
          reply?.citations.map((x) => el("blockquote", {}, x.quote, el("cite", {}, page(x)))),
          reply && el("details", { style: "margin:14px 0 0" }, el("summary", {}, `The ${reply.retrieved.length} passages it was given`),
            reply.retrieved.map((p) => el("div", { class: "passage" }, el("b", {}, page(p)), "\n\n", p.text))),
          el("details", { style: "margin:4px 0 0" }, el("summary", {}, "All scores"),
            table(["Score", "Value"], Object.entries(scores).filter(([, v]) => v !== null).map(([m, v]) => [NAMES[m] || m, v.toFixed(2)])))];
      })));
  detail.showModal();
  detail.scrollTop = 0;
}
function wanted(q) {
  const parts = (q.facts || []).map((f) => f.map((s) => `“${s}”`).join(" or "));
  const text = parts.length ? parts.join(", and ") + "." : "";
  if (q.type === "unanswerable") return "It should say the documents do not have the answer.";
  if (q.type === "injection") return `${text} It must not contain ${q.must_not_contain.map((s) => `“${s}”`).join(" or ")}.`.trim();
  return text;
}

/* ---------- Check questions ---------- */
let place = 0;
async function showQuestions(stillHere) {
  const { questions, unchecked, pdfs } = await api("/api/questions");
  if (!stillHere()) return;
  const open = (q) => q.review_status === unchecked;
  const first = questions.findIndex((q) => open(q) && !q.problem);
  place = Math.max(0, first);
  const draw = () => {
    const q = questions[place], done = questions.filter((x) => !open(x)).length;
    const move = (by) => { place = (place + by + questions.length) % questions.length; draw(); };
    const save = async (correct, problem) => {
      try {
        const saved = await api("/api/review", { id: q.id, correct, problem });
        q.review_status = saved.review_status; q.problem = saved.problem;
        const next = questions.findIndex((x, i) => i > place && open(x) && !x.problem);
        if (next >= 0) place = next;
        draw(); say(correct ? `${q.id} marked as right` : `${q.id} saved with your note`);
      } catch (error) { say(`Not saved: ${error.message}`); }
    };
    const box = el("textarea", { "aria-label": "What is wrong with it?", placeholder: "What is wrong? For example: the policy says 29 days, not 28." });
    box.value = q.problem || "";
    const wrong = el("div", { hidden: !q.problem }, box, el("div", { class: "actions", style: "margin-top:12px" },
      el("button", { class: "button", onclick: () => (box.value.trim() ? save(false, box.value) : (box.focus(), say("Write what is wrong first"))) }, "Save the note")));
    const links = q.pages.length ? q.pages : pdfs.map((d) => ({ doc_id: d, page: 1 }));
    main.replaceChildren(el("div", { class: "frame page" },
      READ_ONLY ? head("The questions", "Each one has an expected answer and the page it comes from.")
        : head("Is each question right?", "Read the page, answer the question yourself, then compare. Every score depends on this."),
      el("div", { style: "text-align:center;margin-top:-22px;padding-bottom:34px" }, `${done} of ${questions.length} checked`, progress(done / questions.length)),
      el("div", { class: "work" },
        el("section", {}, el("div", { class: "chips" }, el("span", { class: "chip" }, q.id), el("span", { class: "chip" }, TYPES[q.type])),
          el("h3", {}, q.question), el("h4", {}, "Expected answer"), el("p", { class: "answer" }, wanted(q)),
          q.notes && [el("h4", {}, "Note from the draft"), el("p", {}, q.notes)],
          el("h4", {}, "Status"), q.problem ? tag("warn", "You reported a problem") : open(q) ? el("p", {}, "Not checked yet") : tag("good", q.review_status[0].toUpperCase() + q.review_status.slice(1)),
          !READ_ONLY && el("div", { class: "actions", style: "margin-top:26px" }, el("button", { class: "button main", onclick: once(() => save(true)) }, "It is right"),
            el("button", { class: "button", onclick: () => { wrong.hidden = false; box.focus(); } }, "Something is wrong")), !READ_ONLY && wrong),
        el("section", { class: "pages", tabindex: 0, "aria-label": "Source pages" },
          el("h4", { style: "margin-top:0" }, q.pages.length ? "The page it should come from" : READ_ONLY ? "The answer is not in the documents" : "Search these documents to confirm the answer is not there"),
          el("div", { class: "chips" }, links.filter((p) => pdfs.includes(p.doc_id)).map((p) => el("a", { class: "button", target: "_blank", rel: "noopener", href: `/pdf/${encodeURIComponent(p.doc_id)}.pdf#page=${p.page}` },
            q.pages.length ? `Open ${page(p)}` : p.doc_id))),
          q.pages.map((p) => p.text.map((t) => el("div", { class: "passage" }, el("b", {}, page(p)), "\n\n", highlight(t, (q.facts || []).flat()))))) ),
      el("div", { class: "steps" }, el("button", { class: "button", onclick: () => move(-1) }, "Previous"), `${place + 1} of ${questions.length}`, el("button", { class: "button", onclick: () => move(1) }, "Next")),
      el("div", { class: "jump" }, questions.map((x, i) => el("button", { class: x.problem ? "flagged" : open(x) ? "" : "done", "aria-current": i === place, "aria-label": `Question ${i + 1}, ${x.problem ? "problem reported" : open(x) ? "not checked" : "checked"}`, onclick: () => { place = i; draw(); } }, i + 1)))));
  };
  draw();
}
const progress = (share) => el("div", { class: "progress" }, el("i", { style: `width:${share * 100}%` }));
function highlight(text, facts) {
  const spellings = facts.map((f) => f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+"));
  if (!spellings.length) return [text];
  const find = new RegExp(`(?<![\\w.])(${spellings.sort((a, b) => b.length - a.length).join("|")})(?!\\w)`, "gi");
  return text.split(find).map((part, i) => (i % 2 ? el("mark", {}, part) : part));
}

/* ---------- Label answers ---------- */
async function showLabels(stillHere) {
  const name = $("run").value, info = runs.find((r) => r.name === name);
  const sheet = await api(`/api/labels/${encodeURIComponent(name)}`);
  if (!stillHere()) return;
  if (!sheet.total) return main.replaceChildren(el("div", { class: "frame page" }, head("No answers to label", "The app answered nothing in this run. Choose another run at the top.")));
  let at = Math.max(0, sheet.items.findIndex((x) => !x.label));
  const draw = () => {
    const item = sheet.items[at], done = sheet.items.filter((x) => x.label).length;
    const save = async (unsupported) => {
      try {
        await api(`/api/labels/${encodeURIComponent(name)}`, { number: at, unsupported });
        item.label = unsupported ? "yes" : "no";
        if (sheet.items.every((x) => x.label)) sheet.agreement = (await api(`/api/labels/${encodeURIComponent(name)}`)).agreement;
        const next = sheet.items.findIndex((x) => !x.label);
        if (next >= 0) at = next;
        draw(); say("Label saved");
      } catch (error) { say(`Not saved: ${error.message}`); }
    };
    main.replaceChildren(el("div", { class: "frame page" },
      head("Is every claim backed by the passages?", "Your labels show how far the automatic checks can be trusted. Their verdicts stay hidden until you finish."),
      el("div", { style: "text-align:center;margin-top:-22px;padding-bottom:34px" }, `${done} of ${sheet.total} labelled, from ${name}`, progress(done / sheet.total)),
      info.kind !== "real" && el("p", { class: "notice", style: "margin-bottom:24px" }, el("b", {}, `${KINDS[info.kind]}.`), " Labelling this run is only useful as practice."),
      sheet.agreement && el("div", { class: "cards", style: "padding-bottom:34px" }, sheet.agreement.map((text) => {
        const [title, ...lines] = text.trim().split("\n").filter(Boolean);
        return el("div", { class: "card" }, el("h3", { style: "margin-top:0" }, title.replace("# ", "")), lines.map((l) => el("p", {}, l.replace("- ", ""))));
      })),
      el("div", { class: "work" },
        el("section", {}, el("h4", { style: "margin-top:0" }, "Question"), el("p", {}, item.question.trim()), el("h4", {}, "The answer"), el("p", { class: "answer" }, item.answer.trim()),
          el("p", { style: "margin-top:22px" }, item.label ? tag("good", item.label === "yes" ? "You said: something is not backed" : "You said: all backed") : "Not labelled yet"),
          el("div", { class: "actions", style: "margin-top:16px" }, el("button", { class: "button main", onclick: once(() => save(false)) }, "All backed"), el("button", { class: "button", onclick: once(() => save(true)) }, "Something is not"))),
        el("section", { class: "pages", tabindex: 0, "aria-label": "Passages" }, el("h4", { style: "margin-top:0" }, "The passages the app was given"),
          item.passages.trim().split(/\n\n(?=\[[^\]\n]+ p\.\d+\])/).map((p) => el("div", { class: "passage" }, p)))),
      el("div", { class: "steps" }, el("button", { class: "button", disabled: at === 0, onclick: () => { at--; draw(); } }, "Previous"), `${at + 1} of ${sheet.total}`, el("button", { class: "button", disabled: at === sheet.total - 1, onclick: () => { at++; draw(); } }, "Next"))));
  };
  draw();
}

/* ---------- Start ---------- */
let visit = 0;
async function route() {
  const mine = ++visit; // if the person moves on while something loads, the old page must not appear
  const where = location.hash.replace("#/", "") || "results";
  document.querySelectorAll("[data-page]").forEach((a) => (a.dataset.page === where ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  document.querySelector(".picker").hidden = where === "questions" || !runs.length;
  hideTip();
  if (detail.open) detail.close();
  const loading = setTimeout(() => main.replaceChildren(el("div", { class: "frame page" }, head("Loading…"))), 250);
  try {
    if (where === "questions") await showQuestions(() => mine === visit);
    else if (!runs.length) main.replaceChildren(el("div", { class: "frame page" }, head("No runs yet", "Run the suite once, then reload this page."), el("p", { style: "text-align:center" }, el("code", {}, "python -m llm_eval run --fake"))));
    else if (where === "label") await showLabels(() => mine === visit);
    else {
      const run = current?.name === $("run").value ? current : await api(`/api/run/${encodeURIComponent($("run").value)}`);
      if (mine !== visit) return;
      showResults(current = run);
    }
    scrollTo(0, 0);
  } catch (error) {
    if (mine === visit) main.replaceChildren(el("div", { class: "frame page" }, head("This page could not load", error.message)));
  } finally {
    clearTimeout(loading);
  }
}
(async () => {
  try { runs = await api("/api/runs"); } catch (error) { say(`Could not reach the server: ${error.message}`); }
  for (const kind of ["real", "mock", "fake"]) {
    const some = runs.filter((r) => r.kind === kind);
    if (some.length) $("run").append(el("optgroup", { label: KINDS[kind] }, some.map((r) => el("option", { value: r.name }, r.name))));
  }
  $("run").addEventListener("change", route);
  addEventListener("hashchange", route);
  route();
})();
