"""Build an example transcribed from a report, check it, and write which results the transcription supports.

Usage: uv run python -m gpkg_portrayal.examples [24-010-compusult] [--out reports/24-010-examples.md]

An example is a folder under examples/ with examples.sql (the transcription, applied to the core and the empty
extension tables), example.toml (the stand-ins, the questions, how each result is grouped, and the mapping of
the report's requirement identifiers) and, optionally, tech-maven.md or other prose that the report includes
(listed under `include` in example.toml). Results are grouped as evidence (what the transcribed values show),
or as resting on a stand-in: a value the figures don't show. The report also lists the questions that would
settle the second group.
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from gpkg_portrayal.build import EXAMPLES, ROOT, build_example
from gpkg_portrayal.spec_model import load_snapshot
from gpkg_portrayal.validate import OUTCOMES, Result, validate

SPEC_REPO = "https://github.com/opengeospatial/geopackage"


@dataclass
class Grouped:
    result: Result
    rule: dict | None

    @property
    def rests_on(self) -> list[str]:
        return list(self.rule.get("rests_on", [])) if self.rule else []


def load_example(folder: Path) -> dict:
    return tomllib.loads((folder / "example.toml").read_text(encoding="utf-8"))


def problems(meta: dict) -> list[str]:
    """What is wrong with example.toml itself: unknown ids, and rules without the keys they need."""
    out = []
    stand_ins = {s["id"] for s in meta.get("stand_in", [])}
    questions = {q["id"] for q in meta.get("question", [])}
    for rule in meta.get("result", []):
        if "check" not in rule:
            out.append(f"a [[result]] without a check: {rule}")
        out += [f"[[result]] {rule.get('requirement')} / {rule.get('check')}: no stand-in {s!r}"
                for s in rule.get("rests_on", []) if s not in stand_ins]
        if "question" in rule and rule["question"] not in questions:
            out.append(f"[[result]] {rule.get('requirement')} / {rule.get('check')}: no question {rule['question']!r}")
    return out


def matches(rule: dict, result: Result) -> bool:
    if rule.get("check") != result.check:
        return False
    if "requirement" in rule and rule["requirement"] != result.requirement:
        return False
    if "part" in rule and rule["part"] != result.part:
        return False
    return "contains" not in rule or any(rule["contains"] in text for text in [result.message, *result.evidence])


def group(results: list[Result], rules: list[dict]) -> tuple[list[Grouped], list[dict]]:
    """Each result with the first rule that matches it, and the rules that matched nothing."""
    used, out = set(), []
    for result in results:
        index = next((i for i, rule in enumerate(rules) if matches(rule, result)), None)
        if index is not None:
            used.add(index)
        out.append(Grouped(result, rules[index] if index is not None else None))
    return out, [rule for i, rule in enumerate(rules) if i not in used]


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def result_rows(grouped: list[Grouped], questions: dict[str, int], with_stand_ins: bool) -> list[str]:
    head = "| Requirement | Part | Check | Outcome | Result |"
    rule = "|---|---|---|---|---|"
    if with_stand_ins:
        head, rule = head + " Rests on |", rule + "---|"
    rows = [head, rule]
    for g in grouped:
        r = g.result
        text = cell(r.message)
        if r.evidence:
            text += "<br>" + "<br>".join(cell(e) for e in r.evidence)
        if g.rule and g.rule.get("note"):
            text += f"<br>*{cell(g.rule['note'])}*"
        if r.finding:
            text += f"<br><sub>finding `{r.finding}`</sub>"
        row = f"| {r.requirement} | {r.part or ''} | {cell(r.check)} | {r.outcome} | {text} |"
        if with_stand_ins:
            stand_ins = ", ".join(f"`{s}`" for s in g.rests_on)
            if g.rule and g.rule.get("question"):
                stand_ins += f"; question {questions[g.rule['question']]}"
            row += f" {stand_ins} |"
        rows.append(row)
    return rows


def counts(grouped: list[Grouped]) -> str:
    c = Counter(g.result.outcome for g in grouped)
    return ", ".join(f"{c[o]} {o}" for o in OUTCOMES if c[o]) or "none"


def hide_hosts(text: str, meta: dict) -> str:
    """The text with the start of URLs listed in `hide_hosts` shown as "…", e.g. "…/data/CULTURAL.json"."""
    for host in meta.get("hide_hosts", []):
        netloc = re.sub(r"^[a-z]+://", "", host).rstrip("/")
        # also where a value was already cut short to its end ("…//host/…", without the scheme)
        text = re.sub(r"…?(?:[a-z]+:)?//" + re.escape(netloc) + "/", "…/", text)
    return text


ANSWER = re.compile(r"^- Question (\d+): (.+)$", re.MULTILINE)


def answers(folder: Path, meta: dict) -> dict[str, tuple[str, str]]:
    """The answers to the example's questions that its included sections give ("- Question N: …", as describe.py
    writes them), by question id: (the section's title, the answer)."""
    ids = [q["id"] for q in meta.get("question", [])]
    out: dict[str, tuple[str, str]] = {}
    for title, name in meta.get("include", []):
        for m in ANSWER.finditer((folder / name).read_text(encoding="utf-8")):
            n = int(m[1])
            if 1 <= n <= len(ids):
                out.setdefault(ids[n - 1], (title, m[2].strip()))
    return out


def render(folder: Path, meta: dict, snapshot: dict, grouped: list[Grouped]) -> str:
    commit_url = f"{SPEC_REPO}/tree/{snapshot['commit_sha']}"
    evidence = [g for g in grouped if not g.rests_on]
    resting = [g for g in grouped if g.rests_on]
    questions = {q["id"]: n for n, q in enumerate(meta.get("question", []), start=1)}
    answered = answers(folder, meta)
    settles: dict[str, list[Grouped]] = {}
    for g in resting:
        if g.rule and g.rule.get("question"):
            settles.setdefault(g.rule["question"], []).append(g)
    rel = folder.relative_to(ROOT).as_posix()

    out = [
        f"# {meta['title']}, checked against 24-050",
        "",
        (f"Generated by `uv run python -m gpkg_portrayal.examples {folder.name}` from [`{rel}`](../{rel}) and "
         f"`opengeospatial/geopackage` {snapshot['branch']} @ [{snapshot['commit']}]({commit_url}). "
         "Don't edit it by hand."),
        "",
        (f"[OGC 24-010]({meta['source']}) reports the March 2024 code sprint on Releasable Basemap Tiles (RBT) in "
         "GeoPackage. Its Annex B shows the tables of an RBT GeoPackage that "
         f"{meta['producer']} made, as screenshots (Figures {meta['figures']}). "
         f"[`examples.sql`](../{rel}/examples.sql) transcribes what the figures show, and nothing else. Where a "
         "table needs a value the figures don't show, a stand-in takes its place: a *placeholder* for a value in "
         "a table that 24-050 or 24-049 defines, or a *stub* for a row or table that only has to exist so that "
         f"references resolve. Transcribed by {meta['transcribed_by']}."),
        "",
        meta["structure"],
        "",
        ("The validator checks the result against 24-050 and 24-049 requirement by requirement. Each result "
         "below is either evidence, meaning it rests only on transcribed values, or rests on a stand-in, in "
         "which case the [questions for Compusult](#questions-for-compusult) would settle it. This checks a "
         "GeoPackage against a draft; it is not a conformance test. Where a result differs from the text, either "
         "the GeoPackage or the text may be what should change: that is for the GeoPackage SWG to decide."),
        "",
        "| | Results | Outcomes |",
        "|---|---|---|",
        f"| [Evidence from the figures](#evidence-from-the-figures) | {len(evidence)} | {counts(evidence)} |",
        f"| [Resting on a stand-in](#resting-on-a-stand-in) | {len(resting)} | {counts(resting)} |",
        "",
        "## In short",
        "",
        *[f"- {h}" for h in meta.get("highlights", [])],
        "",
        "## Evidence from the figures",
        "",
        *result_rows(evidence, questions, with_stand_ins=False),
        "",
        "## Resting on a stand-in",
        "",
        *result_rows(resting, questions, with_stand_ins=True),
        "",
        "## Questions for Compusult",
        "",
    ]
    for q in meta.get("question", []):
        n = questions[q["id"]]
        line = f"{n}. {q['ask']} *Why:* {q['why']}"
        if q["id"] in settles:
            line += " *Would settle:* " + "; ".join(
                f"{g.result.requirement}{f' part {g.result.part}' if g.result.part else ''}, {g.result.check}"
                for g in settles[q["id"]]) + "."
        if q["id"] in answered:
            title, answer = answered[q["id"]]
            line += f" **Answered** by the section \"{title}\" below: {answer}"
        out.append(line)
    out += [
        "",
        "## Stand-ins",
        "",
        "| Id | Kind | Where | What the figures show | What stands in |",
        "|---|---|---|---|---|",
        *[f"| `{s['id']}` | {s['kind']} | {cell(s['where'])} | {cell(s['shown'])} | {cell(s['instead'])} |"
          for s in meta.get("stand_in", [])],
        "",
        "## 24-010's requirement identifiers",
        "",
        ("24-010 numbers its requirements `/req/rbt/*`. Those that 24-050 and 24-049 carry on have these "
         "identifiers there; the rest belong to the RBT profile or to vector tiles, which 24-050 doesn't cover. "
         "Whether the texts still agree isn't checked here."),
        "",
        "| 24-010 | 24-050 or 24-049 |",
        "|---|---|",
        *[f"| {m['rbt']} | {m['here'] or '(' + m.get('about', 'none') + ')'} |" for m in meta.get("mapping", [])],
    ]
    for title, name in meta.get("include", []):
        out += ["", f"## {title}", "", (folder / name).read_text(encoding="utf-8").strip()]
    out += [
        "",
        "## Reproduce",
        "",
        "```sh",
        f"uv run python -m gpkg_portrayal.build --example {folder.name}       # work/{folder.name}.gpkg",
        f"uv run python -m gpkg_portrayal.validate work/{folder.name}.gpkg",
        f"uv run python -m gpkg_portrayal.examples {folder.name}              # this page",
        "```",
    ]
    return hide_hosts("\n".join(out) + "\n", meta)


def run(name: str, out: Path | None = None) -> tuple[Path, list[str]]:
    """Build, check and write the report; returns its path and what was wrong with example.toml."""
    folder = EXAMPLES / name
    meta = load_example(folder)
    snapshot = load_snapshot()
    gpkg = build_example(folder, ROOT / "work" / f"{name}.gpkg", snapshot)
    grouped, unused = group(validate(gpkg, snapshot), meta.get("result", []))
    issues = problems(meta) + [f"[[result]] {r['requirement']} / {r['check']} matches no result" for r in unused]
    path = out or ROOT / meta.get("report", f"reports/{name}.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(folder, meta, snapshot, grouped), encoding="utf-8", newline="\n")
    return path, issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("example", nargs="?", default="24-010-compusult", help="a folder under examples/")
    parser.add_argument("--out", type=Path, help="where to write the report (default: `report` in example.toml)")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if not (EXAMPLES / args.example / "example.toml").is_file():
        print(f"no example {args.example!r} under {EXAMPLES}", file=sys.stderr)
        return 2
    path, issues = run(args.example, args.out)
    print(path)
    for issue in issues:
        print(f"example.toml: {issue}", file=sys.stderr)
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
