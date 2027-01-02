"""Build the five concept visualizers: python3 build.py  ->  ../visuals/*.html

Code panels are cut from the real project files, found by text, so they cannot drift silently.
"""

import json
from pathlib import Path

from pages import PAGES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
if not (ROOT / "infra").exists():
    ROOT = ROOT / "project-02-report-automation-system"
OUT = HERE.parent / "visuals"


def cut(spec):
    """(file, text on the first line, number of lines, [texts of the lines to mark])"""
    file, start, count, marks = spec
    lines = (ROOT / file).read_text().splitlines()
    first = next(i for i, line in enumerate(lines) if start in line)
    part = lines[first:first + count]
    hit = [i for i, line in enumerate(part) if any(m in line for m in marks)]
    missing = [m for m in marks if not any(m in line for line in part)]
    if missing:
        raise SystemExit(f"{file}: marked text not in the block: {missing}")
    indent = min((len(x) - len(x.lstrip()) for x in part if x.strip()), default=0)
    return {"file": file, "first": first + 1, "lines": [x[indent:] for x in part], "marks": hit}


def main():
    template = (HERE / "template.html").read_text()
    OUT.mkdir(exist_ok=True)
    nav = [[p["slug"], p["short"]] for p in PAGES]
    for page in PAGES:
        data = dict(page)
        for step in data["steps"]:
            if isinstance(step.get("code"), tuple):
                step["code"] = cut(step["code"])
        data["nav"] = nav
        blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
        html = template.replace("__TITLE__", page["short"]).replace("__DATA__", blob)
        (OUT / f"{page['slug']}.html").write_text(html, encoding="utf-8")
    cards = "".join(
        f'<a class="card" href="{p["slug"]}.html"><b>{p["title"]}</b><span>{p["subtitle"]}</span></a>' for p in PAGES
    )
    (OUT / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Research Workbench: Azure concepts</title><style>body{font:16px/1.5 system-ui,sans-serif;background:#fff;color:#13233f;max-width:760px;margin:0 auto;padding:24px}"
        "h1{background:#16315c;color:#fff;border-radius:12px;padding:18px;text-align:center;font-size:24px}"
        ".card{display:block;border:1px solid #c9d8f0;background:#f3f8ff;border-radius:12px;padding:14px 18px;margin:12px 0;text-decoration:none;color:inherit}"
        ".card span{display:block;color:#51617d}</style></head><body><h1>Azure concepts, explained with our project</h1>" + cards
        + '<a class="card" href="architecture.html"><b>Architecture: local vs Azure</b><span>The whole project on one interactive diagram.</span></a></body></html>',
        encoding="utf-8",
    )
    print("built", len(PAGES), "pages")


main()
