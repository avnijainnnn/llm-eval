"""Write the results page as plain files, so it can be put online.

The online copy is read-only: there is no server behind it to save anything."""
import json
import shutil
from pathlib import Path

from . import HERE, Site

FOOTER = """<footer class="foot">A read-only copy. The questions and passages come from Defra staff policies and contain
public sector information licensed under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open
Government Licence v3.0</a>. Not connected to or endorsed by Defra, and not advice.</footer>
<script src="/app.js"></script>"""
CHANGES = {
    '<html lang="en">': '<html lang="en" data-readonly>',
    ">Check questions</a>": ">Questions</a>",
    '      <a href="#/label" data-page="label">Label answers</a>\n': "",
    '<script src="/app.js"></script>': FOOTER,
}


def export(root, names, out):
    site, out = Site(root), Path(out)
    for name in names:
        site.run_dir(name)  # stop before writing anything if a run does not exist
    (out / "data/run").mkdir(parents=True, exist_ok=True)

    def save(path, data):
        (out / "data" / path).write_text(json.dumps(data, ensure_ascii=False), "utf-8")

    save("runs.json", [r for r in site.runs() if r["name"] in names])
    save("questions.json", site.questions())
    for name in names:
        save(f"run/{name}.json", site.run(name))
    page = (HERE / "index.html").read_text("utf-8")
    for old, new in CHANGES.items():
        if page.count(old) != 1:
            raise ValueError(f"index.html changed: expected one {old!r}")
        page = page.replace(old, new)
    (out / "index.html").write_text(page, "utf-8")
    for name in ("app.js", "style.css"):
        shutil.copy(HERE / name, out / name)
