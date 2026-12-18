"""Write the pages published with GitHub Pages: docs/index.html (the front page, see home.py),
docs/requirements.html (every requirement of 24-050 and 24-049 and how it is checked) and docs/examples.html (the
24-010 examples).

Usage: uv run python -m gpkg_portrayal.pages [--check]

The pages are built from what the repository already holds: the snapshot of the requirements, the findings
(findings.json), and the validator's results on the base GeoPackage, on every case and on the 24-010 example,
which this runs. They hold no build date, so they change only when that data changes. With --check nothing is
written, and the exit status is 1 if a page would change. The look and the theme switch come from
cartosym-draft-check (same author, MIT).
"""

from __future__ import annotations

import argparse
import html
import io
import json
import re
import sqlite3
import sys
import tempfile
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from gpkg_portrayal import build, home, visuals
from gpkg_portrayal.examples import Grouped, answers, group, hide_hosts, load_example
from gpkg_portrayal.findings import JSON_OUT as FINDINGS_JSON
from gpkg_portrayal.spec_model import load_snapshot
from gpkg_portrayal.validate import Result, validate

DOCS = build.ROOT / "docs"
REPO = "https://github.com/henrik716/gpkg-portrayal-check"
SPEC = "https://github.com/opengeospatial/geopackage"
EXAMPLE = "24-010-compusult"
PAGES = [("index.html", "Overview"), ("requirements.html", "Requirements"), ("examples.html", "24-010 examples")]
SHOWN_KINDS = ("requirement", "recommendation", "permission")
SET_ASIDE = {"intended", "explained"}

CSS = """@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;600&display=swap');
:root { color-scheme: light; --bg:#fbfaf7; --fg:#1f2328; --muted:#5b6370; --card:#fff; --line:#e3e0d8;
  --accent:#4c33a2; --accent-fill:#3b178c; --accent-hover:#32127a; --accent-bg:#f2f2ff;
  --badge-bg:#e6e5ff; --badge-fg:#32127a; --differs:#b03a2e; --unspecified:#b45309; }
:root[data-theme="dark"] { color-scheme: dark; --bg:#16181d; --fg:#e8e6e1; --muted:#a3a9b3; --card:#1f2229; --line:#30343c;
  --accent:#b3aef5; --accent-fill:#614cbd; --accent-hover:#4c33a2; --accent-bg:#1e0d4e;
  --badge-bg:#32127a; --badge-fg:#e6e5ff; --differs:#f28b82; --unspecified:#fbbf24; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { color-scheme: dark; --bg:#16181d; --fg:#e8e6e1;
  --muted:#a3a9b3; --card:#1f2229; --line:#30343c; --accent:#b3aef5; --accent-fill:#614cbd; --accent-hover:#4c33a2;
  --accent-bg:#1e0d4e; --badge-bg:#32127a; --badge-fg:#e6e5ff; --differs:#f28b82; --unspecified:#fbbf24; } }
* { box-sizing: border-box; }
[id] { scroll-margin-top: 64px; }
body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.55 "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif; }
code, pre { font-family: "IBM Plex Mono", ui-monospace, Consolas, monospace; font-size: .92em; }
main { max-width: 1320px; margin: 0 auto; padding: 32px 16px 64px; }
h1 { font-size: 26px; margin: 0 0 6px; } h2 { font-size: 19px; margin: 0 0 8px; } h3 { font-size: 16px; margin: 18px 0 6px; }
.lead { color: var(--muted); max-width: 820px; }
.provenance, .note { font-size: 13px; color: var(--muted); }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 20px; margin: 22px 0; }
.card.notyet { background: var(--accent-bg); }
a { color: inherit; text-decoration: underline; text-decoration-color: var(--accent); text-decoration-thickness: 1.5px; text-underline-offset: 2px; }
a:hover { color: var(--accent); }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
.table-wrap { overflow-x: auto; }
.reqtable td { font-size: 13.5px; } .reqtable td:first-child { width: 34%; } .reqtable td:nth-child(2) { width: 30%; }
details { margin-top: 6px; font-size: 13px; } details > summary { cursor: pointer; color: var(--muted); }
pre { overflow-x: auto; background: var(--bg); padding: 10px; border-radius: 6px; font-size: 12px; }
ul.parts { margin: 4px 0 8px; padding-left: 18px; } ul.parts ul { padding-left: 18px; }
.rid { font-weight: 600; } .rid code { font-size: 13px; }
.desc { color: var(--muted); font-size: 13px; }
.chip { display:inline-block; font-size: 11.5px; padding: 1px 7px; border-radius: 99px; background: var(--bg);
  border: 1px solid var(--line); margin: 1px 2px; white-space: nowrap; }
.badge { display:inline-block; font-size: 11.5px; font-weight: 600; padding: 1px 7px; border-radius: 99px;
  background: var(--badge-bg); color: var(--badge-fg); margin-right: 6px; }
.out { display:inline-block; font-size: 11.5px; font-weight: 600; padding: 0 6px; border-radius: 4px; border: 1px solid var(--line); margin-right: 6px; }
.out.differs { color: var(--differs); border-color: var(--differs); }
.out.unspecified { color: var(--unspecified); border-color: var(--unspecified); }
.out.holds, .out.not-checked, .out.not-applicable { color: var(--muted); }
.sub.addressed { color: var(--accent); }
.answer { margin: 6px 0 12px; padding: 8px 10px; border-left: 3px solid var(--accent); background: var(--bg); border-radius: 0 6px 6px 0; font-size: 13.5px; }
.item { margin: 4px 0 8px; } .item .sub { color: var(--muted); font-size: 12.5px; }
.aside { opacity: .65; }
.fid { font-size: 11.5px; color: var(--muted); }
.label { font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; margin: 8px 0 2px; }
.label:first-child { margin-top: 0; }
.none { color: var(--muted); font-style: italic; }
.permalink { margin-left: 6px; font-size: 13px; color: var(--muted); text-decoration: none; opacity: .5; }
.permalink:hover { opacity: 1; color: var(--accent); }
.filters { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin: 14px 0 4px; }
.filters button { font: inherit; font-size: 13px; padding: 3px 10px; border-radius: 99px; border: 1px solid var(--line);
  background: var(--card); color: var(--fg); cursor: pointer; }
.filters button[aria-pressed="true"] { background: var(--accent-bg); color: var(--accent); border-color: var(--accent); font-weight: 600; }
#shown { font-size: 13px; color: var(--muted); }
.topbar { position: sticky; top: 0; z-index: 10; background: var(--card); border-bottom: 1px solid var(--line); line-height: 1.4; }
.topbar-in { max-width: 1320px; margin: 0 auto; padding: 8px 16px; display: flex; align-items: center; gap: 6px 14px; flex-wrap: wrap; }
.topbar .brand { font-weight: 600; margin-right: 6px; color: var(--fg); text-decoration: none; }
.topbar .brand:hover { color: var(--accent); }
.topbar nav { display: flex; gap: 4px; flex-wrap: wrap; }
.topbar nav a { padding: 4px 10px; border-radius: 6px; text-decoration: none; color: var(--fg); font-size: 14px; }
.topbar nav a:hover { background: var(--bg); }
.topbar nav a.active { background: var(--accent-bg); font-weight: 600; box-shadow: inset 0 -2px 0 var(--accent); }
.topbar .tools { margin-left: auto; display: flex; gap: 8px; align-items: center; }
.topbar .theme, .topbar .jump { font: inherit; font-size: 13px; padding: 4px 8px; border-radius: 6px; border: 1px solid var(--line);
  background: var(--card); color: var(--fg); }
.topbar .theme { cursor: pointer; white-space: nowrap; } .topbar .jump { max-width: 320px; }
@media (max-width: 640px) { .topbar .tools { margin-left: 0; } .topbar .jump { max-width: 100%; } }
"""

THEME_SCRIPT = """<script>
(() => {
  const modes = ["auto", "light", "dark"], labels = { auto: "◐ Auto", light: "☀ Light", dark: "☾ Dark" };
  const b = document.querySelector(".topbar .theme");
  let mode = "auto";
  try { mode = localStorage.getItem("theme") || "auto"; } catch (e) {}
  const apply = () => {
    if (mode === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", mode);
    b.textContent = labels[mode] || labels.auto;
    b.title = "Theme: " + mode + (mode === "auto" ? " (follows your system)" : "") + ". Click to change.";
  };
  b.addEventListener("click", () => {
    mode = modes[(modes.indexOf(mode) + 1) % modes.length];
    try { localStorage.setItem("theme", mode); } catch (e) {}
    apply();
  });
  apply();
  const jump = document.querySelector(".topbar .jump");
  if (jump) jump.addEventListener("change", () => { if (jump.value) location.hash = jump.value; jump.value = ""; });
})();
</script>"""

FILTER_SCRIPT = """<script>
(() => {
  const rows = [...document.querySelectorAll("tr.req-row")], shown = document.getElementById("shown");
  const buttons = [...document.querySelectorAll(".filters button")];
  const show = (key) => {
    let n = 0;
    for (const r of rows) { const on = key === "all" || r.dataset[key] === "1"; r.hidden = !on; n += on; }
    for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.filter === key));
    shown.textContent = n + " of " + rows.length + " shown";
  };
  for (const b of buttons) b.addEventListener("click", () => show(b.dataset.filter));
  show("all");
})();
</script>"""


# --- the data ---

@dataclass
class CaseResult:
    path: str  # relative to the repository
    breaks: str
    results: list[Result]


@dataclass
class Data:
    snapshot: dict
    findings: list[dict]
    base: list[Result]
    cases: list[CaseResult]
    meta: dict
    example: list[Grouped]
    rows: dict[str, list[tuple]]  # rows of the example GeoPackage, for the figures


EXAMPLE_QUERIES = {
    "styles": "SELECT id, style FROM gpkgext_styles ORDER BY id",
    "sa": "SELECT id, title, uri FROM gpkgext_semantic_annotations ORDER BY id",
    "sa_reference": "SELECT table_name, key_column_name, key_value, sa_id FROM gpkgext_sa_reference ORDER BY rowid",
    "contents": "SELECT rowid, table_name, identifier FROM gpkg_contents ORDER BY rowid",
}


def example_rows(gpkg: Path) -> dict[str, list[tuple]]:
    with closing(sqlite3.connect(gpkg)) as conn:
        return {name: [tuple(r) for r in conn.execute(sql)] for name, sql in EXAMPLE_QUERIES.items()}


def gather(snapshot: dict | None = None) -> Data:
    """Run the validator on the base GeoPackage, every case and the example, and read the findings."""
    snapshot = snapshot or load_snapshot()
    findings = json.loads(FINDINGS_JSON.read_text(encoding="utf-8"))["findings"]
    folder = build.EXAMPLES / EXAMPLE
    meta = load_example(folder)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        base = validate(build.build_base(work / "base.gpkg", snapshot), snapshot)
        cases = []
        for path in build.all_cases():
            case = build.read_case(path)
            gpkg = build.build_case(case, work / f"{path.parent.name}-{path.stem}.gpkg", snapshot)
            cases.append(CaseResult(path.relative_to(build.ROOT).as_posix(), case.breaks, validate(gpkg, snapshot)))
        gpkg = build.build_example(folder, work / "example.gpkg", snapshot)
        example, _ = group(validate(gpkg, snapshot), meta["result"])
        rows = example_rows(gpkg)
    return Data(snapshot, findings, base, cases, meta, example, rows)


# --- text ---

def esc(text: str) -> str:
    return html.escape(text, quote=True)


INLINE_MD = re.compile(r"(\[[^\]]+\]\([^)\s]+\)|`[^`]+`)")


def md(text: str) -> str:
    """Markdown inline: `code`, [text](url), **strong**, *emphasis*; everything else escaped."""
    out = []
    for token in INLINE_MD.split(text):
        if token.startswith("`") and token.endswith("`") and len(token) > 1:
            out.append(f"<code>{esc(token[1:-1])}</code>")
        elif m := re.fullmatch(r"\[([^\]]+)\]\(([^)\s]+)\)", token):
            out.append(f'<a href="{esc(m[2])}">{md(m[1])}</a>')
        else:
            token = esc(token)
            token = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", token)
            token = re.sub(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", token)
            out.append(token)
    return "".join(out)


def md_blocks(text: str) -> str:
    """Paragraphs and "- " lists of Markdown."""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.splitlines()
        if all(line.startswith("- ") for line in lines):
            out.append("<ul>" + "".join(f"<li>{md(line[2:])}</li>" for line in lines) + "</ul>")
        else:
            out.append(f"<p>{md(' '.join(lines))}</p>")
    return "\n".join(out)


def adoc(text: str) -> str:
    """AsciiDoc inline, as the requirement text uses it: `code` and url[label]; everything else escaped."""
    out = []
    for token in re.split(r"(`[^`]+`|https?://[^\s\[]+\[[^\]]*\])", text):
        if token.startswith("`") and token.endswith("`") and len(token) > 1:
            out.append(f"<code>{esc(token[1:-1])}</code>")
        elif m := re.fullmatch(r"(https?://[^\s\[]+)\[([^\]]*)\]", token):
            out.append(f'<a href="{esc(m[1])}">{esc(m[2] or m[1])}</a>')
        else:
            out.append(esc(token))
    return "".join(out)


def slug(identifier: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", identifier.lower()).strip("-")


def spec_link(snapshot: dict, file: str, line: int) -> str:
    name = file.rsplit("/", 1)[-1]
    return f'<a href="{SPEC}/blob/{snapshot["commit_sha"]}/{file}#L{line}">{esc(name)}:{line}</a>'


def outcome(name: str) -> str:
    return f'<span class="out {name}">{name}</span>'


def part_of(result: Result) -> str:
    return f"part {result.part} · " if result.part else ""


# --- the frame ---

def page(active: str, title: str, description: str, body: str, jump: list[tuple[str, str]] | None = None,
         scripts: str = "") -> str:
    links = "".join(f'<a href="{href}"{" class=\"active\" aria-current=\"page\"" if href == active else ""}>'
                    f"{label}</a>" for href, label in PAGES)
    select = ""
    if jump:
        options = '<option value="">Jump to…</option>' + "".join(
            f'<option value="{esc(anchor)}">{esc(label)}</option>' for anchor, label in jump)
        select = f'<select class="jump" aria-label="Jump to a requirement">{options}</select>'
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{esc(title)}</title>\n<meta name=\"description\" content=\"{esc(description)}\">\n"
        f"<style>{CSS}{visuals.CSS}{home.CSS}</style></head><body>\n"
        '<header class="topbar"><div class="topbar-in"><a class="brand" href="index.html">GeoPackage Portrayal draft check</a>'
        f'<nav aria-label="Pages">{links}</nav><div class="tools">{select}'
        '<button class="theme" type="button" aria-label="Switch between light and dark">◐ Auto</button></div></div></header>\n'
        f"{THEME_SCRIPT}\n<main>\n{body}\n</main>\n{scripts}\n</body></html>\n"
    )


# --- the requirements page ---

def requirement_cell(data: Data, ident: str, req: dict) -> str:
    parts = []
    for n, part in enumerate(req["parts"], start=1):
        items = "".join(f"<li>{adoc(item)}</li>" for item in part.get("items", []))
        number = f"Part {n}: " if len(req["parts"]) > 1 else ""
        parts.append(f"<li>{number}{adoc(part['text'])}" + (f"<ul>{items}</ul>" if items else "") + "</li>")
    examples = "".join(f"<pre>{esc(example['sql'])}</pre>" for example in req["examples"])
    tests = [i for i, r in data.snapshot["requirements"].items()
             if r["kind"] == "abstract-test" and ident in r["metadata"].get("target", [])]
    test = (", ".join(f"<code>{esc(t)}</code>" for t in tests) if tests else '<span class="none">none</span>')
    return (
        f'<div class="rid"><code>{esc(ident)}</code><a class="permalink" href="#{slug(ident)}" '
        'title="A link to this requirement">#</a></div>'
        f'<div class="desc">{esc(req["kind"])} · {esc(req["description"] or "")} · '
        f'{spec_link(data.snapshot, req["file"], req["line"])}</div>'
        f'<details><summary>text</summary><ul class="parts">{"".join(parts)}</ul></details>'
        + (f"<details><summary>example SQL</summary>{examples}</details>" if examples else "")
        + f'<div class="desc">Abstract test: {test}</div>'
    )


def checks_cell(data: Data, ident: str) -> str:
    checks: dict[int | None, list[str]] = {}
    for r in data.base:
        if r.requirement == ident and r.check not in checks.setdefault(r.part, []):
            checks[r.part].append(r.check)
    out = ['<div class="label">Checked by</div>']
    if any(checks.values()):
        for part, names in checks.items():
            label = f"Part {part}: " if part else ""
            out.append(f'<div class="item">{label}' + "".join(f'<span class="chip">{md(c)}</span>' for c in names)
                       + "</div>")
    else:
        out.append('<div class="none">Not checked by the validator.</div>')
    breaking = [(c, r) for c in data.cases for r in c.results if r.requirement == ident and r.outcome == "differs"]
    if breaking:
        out.append('<div class="label">Cases that break it</div>')
        seen = set()
        for case, r in breaking:
            if (case.path, r.part) in seen:
                continue
            seen.add((case.path, r.part))
            name = case.path.removeprefix("cases/").removesuffix(".sql")
            out.append(f'<div class="item"><a href="{REPO}/blob/main/{esc(case.path)}"><code>{esc(name)}</code></a>'
                       f'{f" (part {r.part})" if r.part else ""}<div class="sub">{md(case.breaks)}</div></div>')
    return "".join(out)


def finding_item(f: dict) -> str:
    note = f.get("note") or {}
    aside = f["status"] in SET_ASIDE
    text = (f'<div class="item{" aside" if aside else ""}"><span class="badge">'
            f'{visuals.swatch("cat-" + f["category"])}{esc(f["category"])}</span>'
            f'{md(f["summary"])} <span class="fid">{esc(f["id"])}</span>')
    if note.get("comment"):
        status = f"Set aside, {f['status']}: " if aside else ""
        text += f'<div class="sub">{status}{md(note.get("comment", ""))} ({esc(note.get("by", ""))})</div>'
    if note.get("prs"):
        states = {p["n"]: p["state"] for p in home.load_status()["pr"]}
        prs = ", ".join(f'<a href="{SPEC}/pull/{n}">#{n}</a> ({esc(states.get(n, "open"))})' for n in note["prs"])
        text += f'<div class="sub addressed">Addressed in {prs}</div>'
    return text + "</div>"


def shows_cell(data: Data, ident: str) -> tuple[str, int, bool]:
    """The findings and the 24-010 results; with the number of open findings, and whether the example differs."""
    mine = [f for f in data.findings if f.get("requirement") == ident]
    mine.sort(key=lambda f: f["status"] in SET_ASIDE)
    open_ = sum(f["status"] not in SET_ASIDE for f in mine)
    out = ['<div class="label">Findings on the text</div>']
    out += [finding_item(f) for f in mine] or ['<div class="none">None.</div>']
    results = [g for g in data.example if g.result.requirement == ident]
    questions = {q["id"]: n for n, q in enumerate(data.meta.get("question", []), start=1)}
    differs = any(g.result.outcome == "differs" for g in results)
    if results:
        out.append('<div class="label">In the 24-010 examples</div>')
        holds = [g for g in results if g.result.outcome == "holds" and not g.rests_on]
        for g in results:
            if g in holds:
                continue
            r = g.result
            rests = ""
            if g.rests_on:
                rests = "rests on " + ", ".join(f"<code>{esc(s)}</code>" for s in g.rests_on)
                if g.rule and g.rule.get("question"):
                    rests += f" · question {questions[g.rule['question']]}"
            out.append(f'<div class="item">{outcome(r.outcome)}{part_of(r)}{md(r.check)}: {md(r.message)}'
                       + (f'<div class="sub">{rests}</div>' if rests else "") + "</div>")
        if holds:
            out.append(f'<div class="item">{outcome("holds")}{len(holds)} more checks, on transcribed values: '
                       + ", ".join(md(g.result.check) for g in holds) + "</div>")
    return "".join(out), open_, differs


def glance_rows(data: Data, reqs: dict) -> list[dict]:
    rows = []
    for ident in reqs:
        checks = {(r.part, r.check) for r in data.base if r.requirement == ident}
        cases = {c.path for c in data.cases for r in c.results if r.requirement == ident and r.outcome == "differs"}
        findings = [(f["category"], f["id"], f["summary"]) for f in data.findings
                    if f.get("requirement") == ident and f["status"] not in SET_ASIDE]
        results = [(g.result.outcome, f"{g.result.check}" + (f" (part {g.result.part})" if g.result.part else ""),
                    bool(g.rests_on)) for g in data.example if g.result.requirement == ident]
        rows.append({"ident": ident, "slug": slug(ident), "checks": len(checks), "cases": len(cases),
                     "findings": findings, "results": results})
    return rows


def overview(data: Data, reqs: dict, open_findings: list[dict]) -> list[str]:
    """The two cards at the top: what the documents store, and every requirement at a glance."""
    diagram, columns_note = visuals.table_diagram(
        data.snapshot, Counter(f.get("requirement") for f in open_findings), slug)
    return [
        ('<section class="card" id="tables"><h2>What the two documents store</h2>'
         '<p class="note">The tables of 24-050 and the two of 24-049 it relies on. Solid arrows are the columns the '
         "text calls foreign keys; dashed ones are references by value: a row of any table, named by "
         "<code>table_name</code> and <code>key_value</code>, and a style sheet source whose <code>url</code> is a "
         "GeoDataClass. Click a table for its requirement.</p>"
         f'{diagram}<p class="note">{columns_note} PK: primary key; FK: foreign key.</p></section>'),
        ('<section class="card" id="glance"><h2>At a glance</h2>'
         f'<p class="note">The {len(open_findings)} open findings by category:</p>'
         + visuals.category_bar(Counter(f["category"] for f in open_findings))
         + '<p class="note">Below, one line per requirement: how many checks the validator has for it, how many '
         "test cases break it, its open findings (one block each, by category) and its results in the 24-010 "
         "examples (one dot each, by outcome). Hover over a block or a dot for what it is.</p>"
         + visuals.outcome_legend() + visuals.glance_table(glance_rows(data, reqs)) + "</section>"),
    ]


def requirements_page(data: Data) -> str:
    snap = data.snapshot
    reqs = {i: r for i, r in snap["requirements"].items() if r["kind"] in SHOWN_KINDS}
    open_findings = [f for f in data.findings if f["status"] not in SET_ASIDE]
    kinds = Counter(r["kind"] for r in reqs.values())
    commit = f'<a href="{SPEC}/tree/{snap["commit_sha"]}">{esc(snap["commit"])}</a>'
    body = [
        "<h1>24-050 and 24-049: every requirement and how it is checked</h1>",
        ('<p class="lead">The GeoPackage Extension for Portrayal Information (OGC 24-050) stores styles, style '
        "sheets, symbols and fonts in a GeoPackage; it relies on Semantic Annotations (OGC 24-049) to tie a style "
        "to the data it portrays. For each of their requirements and recommendations, this page shows the text, "
        "what a validator built from that text checks, the test cases that break it, the findings on the text, and "
        "what the tables from the 2024 code sprint give. The work follows "
        f'<a href="{SPEC}/issues/697">opengeospatial/geopackage#697</a>. What it shows are proposals for the '
        "GeoPackage SWG, not decisions. It checks GeoPackages against a draft; it is not a conformance test.</p>"),
        (f'<p class="provenance">Requirement text from <code>opengeospatial/geopackage</code> '
        f"{esc(snap['branch'])} at {commit}. "
        f"{kinds['requirement']} requirements and {kinds['recommendation']} recommendations · "
        f"{len(data.cases)} test cases · {len(open_findings)} open findings "
        f"({sum(f['status'] in SET_ASIDE for f in data.findings)} set aside) · "
        f'<a href="{REPO}">source and data</a> · <a href="{REPO}/blob/main/reports/findings.md">findings report</a>'
        "</p>"),
        *overview(data, reqs, open_findings),
        ('<div class="filters" role="group" aria-label="Show">'
        '<button type="button" data-filter="all">All</button>'
        '<button type="button" data-filter="findings">With open findings</button>'
        '<button type="button" data-filter="example">Differs in the 24-010 examples</button>'
        '<span id="shown"></span></div>'),
    ]
    jump = []
    for document, info in snap["documents"].items():
        mine = {i: r for i, r in reqs.items() if r["document"] == document}
        rows = []
        for ident, req in mine.items():
            jump.append((slug(ident), ident))
            shows, open_, differs = shows_cell(data, ident)
            rows.append(f'<tr class="req-row" id="{slug(ident)}" data-findings="{int(open_ > 0)}" '
                        f'data-example="{int(differs)}"><td>{requirement_cell(data, ident, req)}</td>'
                        f"<td>{checks_cell(data, ident)}</td><td>{shows}</td></tr>")
        whole = [f for f in data.findings if f["document"] == document and not f.get("requirement")]
        whole.sort(key=lambda f: f["status"] in SET_ASIDE)
        body.append(
            f'<section class="card" id="{slug(document)}"><h2>OGC {esc(info["docnumber"])}: {esc(info["title"])}</h2>'
            '<div class="table-wrap"><table class="reqtable"><thead><tr><th>Requirement</th><th>How it is checked</th>'
            f"<th>What it shows</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
            f'<h3 id="{slug(document)}-whole">Findings on the whole document</h3>'
            + ("".join(finding_item(f) for f in whole) or '<div class="none">None.</div>') + "</section>")
    body.append('<p class="note">Outcomes: <em>holds</em>, the GeoPackage does what the text says; <em>differs</em>, '
                "it does something else; <em>unspecified</em>, it does something the text doesn't settle; "
                "<em>not-checked</em>, the check wasn't run. Where a GeoPackage differs, either the GeoPackage or "
                "the text may be what should change.</p>")
    return page("requirements.html", "GeoPackage Portrayal: requirements and how they are checked",
                "Every requirement of OGC 24-050 and 24-049, what a validator checks, the test cases, the findings "
                "on the text and the 2024 code-sprint tables.", "\n".join(body), jump, FILTER_SCRIPT)


# --- the front page ---

def home_page(data: Data) -> str:
    snap, status = data.snapshot, home.load_status()
    reqs = {i: r for i, r in snap["requirements"].items() if r["kind"] in SHOWN_KINDS}
    open_findings = [f for f in data.findings if f["status"] not in SET_ASIDE]
    kinds = Counter(r["kind"] for r in reqs.values())
    evidence = [g for g in data.example if not g.rests_on]
    resting = [g for g in data.example if g.rests_on]
    commit = f'<a href="{SPEC}/tree/{snap["commit_sha"]}">{esc(snap["commit"])}</a>'
    def req(name: str, label: str) -> str:
        ident = name if name.startswith("/") else f"/req/geopackage-styling/{name}"
        return f'<a href="requirements.html#{slug(ident)}"><code>{esc(label)}</code></a>'

    callouts = [
        (1, f"Hillshade at 20% opacity: a rule in the style sheet ({req('style-sheets', 'gpkgext_stylesheets')}) for the "
            "tiles in <code>hillshade3395</code>."),
        (2, "Why the town is drawn at all: the style and the cultural vector tiles are annotated with the same "
            "GeoDataClass (24-049)."),
        (3, f"The lighthouse: the symbol named in the rule ({req('symbols', 'gpkgext_symbols')}), a rectangle "
            f"({req('symbol-images', 'gpkgext_symbol_images')}) of a sprite sheet stored in the file "
            f"({req('symbol-content', 'gpkgext_symbol_content')})."),
        (4, f"The label, in Noto Sans from {req('fonts', 'gpkgext_fonts')}."),
        (5, f"Road colour and width: another rule of the same style ({req('styles', 'gpkgext_styles')})."),
    ]
    steps = [
        ("The data", home.data_svg(),
         "A GeoPackage lists its tiles and features in <code>gpkg_contents</code>.",
         '<a href="https://www.geopackage.org/spec/">GeoPackage</a> core'),
        ("Its GeoDataClass", home.class_svg(),
         "Semantic annotations tie the data and the style that portrays it to the same class.",
         f'{req("/req/geopackage-semantic/semantic-annotations", "gpkgext_semantic_annotations")} (24-049); a requirement for it is '
         f'proposed in <a href="{SPEC}/pull/703">#703</a>'),
        ("A style for it", home.style_svg(),
         "A style is one row; its style sheets, one per encoding, say how each feature type is drawn.",
         f"{req('styles', 'gpkgext_styles')}, {req('style-sheets', 'gpkgext_stylesheets')}"),
        ("The symbols it names", home.sprite_svg(),
         "A name in the style sheet finds a symbol; the symbol finds its rectangle in a sprite sheet.",
         f"{req('symbols', 'gpkgext_symbols')}, {req('symbol-images', 'gpkgext_symbol_images')}, "
         f"{req('symbol-content', 'gpkgext_symbol_content')}"),
        ("The fonts", home.font_svg(),
         "Labels are set in fonts stored in the file, as a font file, as glyph ranges, or both.",
         req("fonts", "gpkgext_fonts")),
    ]
    flow = "".join(f'<div class="step"><h3><span class="num">{n}</span>{esc(title)}</h3><div class="pic">{pic}</div>'
                   f'<p>{text}</p><div class="tables">{tables}</div></div>'
                   for n, (title, pic, text, tables) in enumerate(steps, start=1))
    glance = glance_rows(data, reqs)
    cards = [
        home.tile("requirements.html", "Requirements",
                  f"All {kinds['requirement']} requirements and {kinds['recommendation']} recommendations of 24-050 "
                  f"and 24-049: the text, what the validator checks, the {len(data.cases)} test cases that break "
                  "it, and the findings on the text.",
                  home.glance_thumb(glance)),
        home.tile("examples.html", "The 24-010 examples",
                  "Compusult's RBT GeoPackage from the 2024 code sprint, transcribed from the report's figures "
                  "and checked; and the same run's Europe export, read.",
                  home.examples_thumb([("Evidence from the figures", outcomes(evidence)),
                                       ("Resting on a stand-in", outcomes(resting))], visuals.OUTCOME_ORDER)),
        home.tile(f"{REPO}/blob/main/reports/findings.md", "Findings on the text",
                  f"{len(open_findings)} open findings: where the text and its example SQL disagree, what the SQL "
                  "decides that the text leaves open, and what is missing. "
                  f"{sum(bool((f.get('note') or {}).get('prs')) for f in open_findings)} of them are addressed in "
                  "our open pull requests.",
                  home.findings_thumb(Counter(f["category"] for f in open_findings), visuals.CATEGORY_ORDER)),
        home.tile(REPO, "Source and test cases",
                  "The extractor, the validator, the base GeoPackage and its test cases, and the tools that write "
                  "the examples back into the specification.",
                  "<pre>$ … gpkg_portrayal.validate my.gpkg\n\n"
                  "/req/geopackage-styling/symbols\n"
                  "  holds        part 1  table\n  holds        part 1  columns\n"
                  "  differs      part 1  `uri` is a URI\n  not-checked  part 1  `uri` resolves</pre>"),
    ]
    body = f"""{home.defs()}
<section class="hero"><figure class="map">{home.map_svg()}</figure>
<div><p class="eyebrow">OGC 24-050 · GeoPackage portrayal</p>
<h1>Checking the GeoPackage portrayal requirements against real files</h1>
<p class="lead">The GeoPackage Extension for Portrayal Information (OGC 24-050) lets one GeoPackage carry the look of
its maps: styles, style sheets, symbols and fonts, tied to the data through Semantic Annotations (OGC 24-049). This
site checks the requirement text with a validator built from it, test cases that break it, and the GeoPackages of
the 2024 code sprint. What it shows are proposals for the GeoPackage SWG, not decisions;
it is not a conformance test.</p>
<div class="ctas"><a class="btn primary" href="requirements.html">Every requirement</a>
<a class="btn" href="examples.html">The 24-010 examples</a></div></div></section>
<ol class="callouts">{"".join(f'<li><span class="num">{n}</span><span>{t}</span></li>' for n, t in callouts)}</ol>
<p class="note">The map is drawn for this page; no image from the code-sprint GeoPackages is used.</p>

<h2 class="section-title">From the data to the map, in five tables</h2>
<p class="section-lead">How a client that opens the GeoPackage finds the look of what it draws: follow the
lighthouse.</p>
<div class="flow">{flow}</div>

<h2 class="section-title">One rule, four encodings</h2>
<p class="section-lead">The lighthouse rule in each style sheet format 24-050 provides for. Each names the feature
type, the symbol and the font by what the tables hold. Shortened from 24-050 and the pull requests that add the
encodings.</p>
<section class="card">{home.encodings()}</section>

<h2 class="section-title">Explore</h2>
<div class="cards">{"".join(cards)}</div>

{home.status_card(status)}
{home.beyond_card(status)}
<p class="provenance">Requirement text from <code>opengeospatial/geopackage</code> {esc(snap['branch'])} at {commit}.
<a href="{REPO}">Source and data</a>.</p>"""
    return page("index.html", "GeoPackage Portrayal draft check",
                "Checks of the requirement text of OGC 24-050 (GeoPackage portrayal) and 24-049 (semantic "
                "annotations): a validator, test cases and the 2024 code-sprint GeoPackages.", body,
                scripts=home.SCRIPT)


# --- the 24-010 examples page ---

def result_table(groups: list[Grouped], questions: dict[str, int], with_stand_ins: bool) -> str:
    head = "<th>Requirement</th><th>Part</th><th>Check</th><th>Outcome</th><th>Result</th>"
    rows = []
    for g in groups:
        r = g.result
        text = md(r.message)
        if r.evidence:
            text += "<br>" + "<br>".join(md(e) for e in r.evidence)
        if g.rule and g.rule.get("note"):
            text += f'<div class="sub"><em>{md(g.rule["note"])}</em></div>'
        if r.finding:
            text += f'<div class="fid">finding {esc(r.finding)}</div>'
        cells = (f"<td><code>{esc(r.requirement)}</code></td><td>{r.part or ''}</td><td>{md(r.check)}</td>"
                 f"<td>{outcome(r.outcome)}</td><td>{text}</td>")
        if with_stand_ins:
            rests = ", ".join(f"<code>{esc(s)}</code>" for s in g.rests_on)
            if g.rule and g.rule.get("question"):
                rests += f"; question {questions[g.rule['question']]}"
            cells += f"<td>{rests}</td>"
        rows.append(f"<tr>{cells}</tr>")
    if with_stand_ins:
        head += "<th>Rests on</th>"
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def outcomes(groups: list[Grouped]) -> Counter:
    return Counter(g.result.outcome for g in groups)


def examples_page(data: Data) -> str:
    meta, snap = data.meta, data.snapshot
    folder = f"{REPO}/tree/main/examples/{EXAMPLE}"
    evidence = [g for g in data.example if not g.rests_on]
    resting = [g for g in data.example if g.rests_on]
    questions = {q["id"]: n for n, q in enumerate(meta.get("question", []), start=1)}
    settles: dict[str, list[Grouped]] = {}
    for g in resting:
        if g.rule and g.rule.get("question"):
            settles.setdefault(g.rule["question"], []).append(g)
    answered = answers(build.EXAMPLES / EXAMPLE, meta)
    question_items = []
    for q in meta.get("question", []):
        item = f"<li>{md(q['ask'])} <em>Why:</em> {md(q['why'])}"
        if q["id"] in settles:
            item += " <em>Would settle:</em> " + "; ".join(
                f"<code>{esc(g.result.requirement)}</code> {part_of(g.result)}{md(g.result.check)}"
                for g in settles[q["id"]])
        if q["id"] in answered:
            title, answer = answered[q["id"]]
            item += (f'<div class="answer"><span class="out holds">answered</span> by '
                     f'<a href="#{slug(title)}">{esc(title)}</a>: {md(answer)}</div>')
        question_items.append(item + "</li>")
    answered_note = (f'<p class="note">{len(answered)} of {len(question_items)} are answered by a GeoPackage read '
                     "below; each answer is under its question.</p>" if answered else "")
    stand_ins = "".join(f"<tr><td><code>{esc(s['id'])}</code></td><td>{esc(s['kind'])}</td><td>{md(s['where'])}</td>"
                        f"<td>{md(s['shown'])}</td><td>{md(s['instead'])}</td></tr>" for s in meta.get("stand_in", []))
    mapping = "".join(f"<tr><td><code>{esc(m['rbt'])}</code></td><td>"
                      + (f"<code>{esc(m['here'])}</code>" if m["here"] else f'<span class="none">{esc(m.get("about", ""))}</span>')
                      + "</td></tr>" for m in meta.get("mapping", []))
    includes = "".join(f'<section class="card" id="{slug(title)}"><h2>{esc(title)}</h2>'
                       f"{md_blocks((build.EXAMPLES / EXAMPLE / name).read_text(encoding='utf-8'))}</section>"
                       for title, name in meta.get("include", []))
    body = f"""<h1>{esc(meta['title'])}, checked against 24-050</h1>
<p class="lead"><a href="{esc(meta['source'])}">OGC 24-010</a> reports the March 2024 code sprint on Releasable Basemap
Tiles (RBT) in GeoPackage. Its Annex B shows the tables of an RBT GeoPackage that {esc(meta['producer'])} made, as
screenshots (Figures {esc(meta['figures'])}). <a href="{folder}">The transcription</a> holds what the figures show
and nothing else; where a table needs a value the figures don't show, a <em>placeholder</em> or a <em>stub</em>
takes its place. Each result is either evidence, resting only on transcribed values, or rests on such a stand-in, in
which case the <a href="#questions">questions for Compusult</a> would settle it. Transcribed by
{esc(meta['transcribed_by'])}.</p>
<p class="lead">{md(meta['structure'])}</p>
<p class="provenance">Checked against <code>opengeospatial/geopackage</code> {esc(snap['branch'])} at
<a href="{SPEC}/tree/{snap['commit_sha']}">{esc(snap['commit'])}</a>. This checks a GeoPackage against a draft; it is
not a conformance test. The same content is in <a href="{REPO}/blob/main/reports/24-010-examples.md">the report</a>.</p>
<section class="card"><h2>In short</h2><ul>{''.join(f'<li>{md(h)}</li>' for h in meta.get('highlights', []))}</ul>
<h3>The results</h3>{visuals.outcome_bars([("Evidence from the figures", outcomes(evidence)),
                                            ("Resting on a stand-in", outcomes(resting))])}</section>
<section class="card" id="associations"><h2>What the semantic annotations tie together</h2><p class="note">In
<code>gpkgext_sa_reference</code> (Figure B.23), each row ties a row of some table to a GeoDataClass. This is what
the rows the figure shows tie together; B.23 is an excerpt, so there may be more. Hover over a box to follow its
lines.</p>{visuals.sa_network(data.rows)}<p class="note">Styles drawn faint have no rows in the excerpt.</p></section>
<section class="card" id="evidence"><h2>Evidence from the figures</h2>{result_table(evidence, questions, False)}</section>
<section class="card" id="resting"><h2>Resting on a stand-in</h2>{result_table(resting, questions, True)}</section>
<section class="card" id="questions"><h2>Questions for Compusult</h2>{answered_note}<ol>{''.join(question_items)}</ol></section>
<section class="card" id="stand-ins"><h2>Stand-ins</h2><div class="table-wrap"><table><thead><tr><th>Id</th><th>Kind</th>
<th>Where</th><th>What the figures show</th><th>What stands in</th></tr></thead><tbody>{stand_ins}</tbody></table></div>
</section>
<section class="card" id="identifiers"><h2>24-010's requirement identifiers</h2><p class="note">24-010 numbers its
requirements <code>/req/rbt/*</code>. Those that 24-050 and 24-049 carry on have these identifiers there; the rest
belong to the RBT profile or to vector tiles, which 24-050 doesn't cover.</p><div class="table-wrap"><table><thead>
<tr><th>24-010</th><th>24-050 or 24-049</th></tr></thead><tbody>{mapping}</tbody></table></div></section>
{includes}"""
    return page("examples.html", f"{meta['title']}, checked against 24-050",
                "The tables of an RBT GeoPackage from the 2024 code sprint (OGC 24-010), transcribed and checked "
                "against OGC 24-050 and 24-049.", hide_hosts(body, meta), scripts=visuals.NETWORK_SCRIPT)


# --- writing ---

def render(data: Data) -> dict[str, str]:
    return {"index.html": home_page(data), "requirements.html": requirements_page(data),
            "examples.html": examples_page(data), ".nojekyll": ""}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if a page would change")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    changed = 0
    for name, text in render(gather()).items():
        path = DOCS / name
        if path.is_file() and path.read_text(encoding="utf-8").replace("\r\n", "\n") == text:
            continue
        changed += 1
        if args.check:
            print(f"would change: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote: {path}")
    if not changed:
        print("the pages are current")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
