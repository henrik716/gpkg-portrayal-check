"""Findings on the text of 24-050 and 24-049: where the text and its example SQL disagree, what the SQL decides
that the text leaves open, and what is missing.

Usage: uv run python -m gpkg_portrayal.findings [--repo ../geopackage]

Automatic findings come from the snapshot (requirements.json). Findings from reading, and notes on findings
(who answered, whether a finding is set aside), come from findings/notes.toml. A finding from reading is
anchored by a quote, which is looked up in the clone of the specification on every run, so its line numbers
stay right and a quote that has gone shows that the text changed. Writes reports/findings.md and
src/gpkg_portrayal/findings.json.

These are findings on a draft, meant as proposals for the GeoPackage SWG: no wording here says whether
anything conforms.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path

from gpkg_portrayal.spec_model import (
    SNAPSHOT,
    SqlColumn,
    SqlTable,
    TextColumn,
    TextTable,
    definitions,
    load_snapshot,
    sql_tables,
    text_tables,
)

ROOT = Path(__file__).resolve().parents[2]
NOTES = ROOT / "findings" / "notes.toml"
REPORT = ROOT / "reports" / "findings.md"
JSON_OUT = Path(__file__).with_name("findings.json")
SPEC_REPO = "https://github.com/opengeospatial/geopackage"

CATEGORIES = {
    "contradiction": "The text and the example SQL disagree, or the text disagrees with itself",
    "inconsistent": "The document does the same thing differently in different places",
    "unstated": "The example SQL decides something the text leaves open",
    "missing": "A reference, test, declaration or definition the document needs is not there",
    "editorial": "Wording, typos, and examples that don't run",
}
SET_ASIDE = {"intended", "explained"}
STATUSES = {"open", *SET_ASIDE}
REQUIREMENT_KINDS = {"requirement", "recommendation", "permission"}


@dataclass
class Finding:
    id: str
    category: str
    document: str
    summary: str
    requirement: str | None = None
    file: str | None = None
    lines: list[int] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    source: str = "automatic"
    quote_found: bool | None = None  # findings from reading: whether the quote is still in the text
    note: dict | None = None  # from notes.toml

    @property
    def status(self) -> str:
        return (self.note or {}).get("status", "open")


def _at(snapshot: dict, requirement: str, **fields) -> Finding:
    req = snapshot["requirements"][requirement]
    return Finding(document=req["document"], requirement=requirement, file=req["file"], lines=[req["line"]], **fields)


def _text(column: TextColumn) -> str:
    return f"Text: {column.text}"


def _sql(column: SqlColumn) -> str:
    return f"SQL: `{column.declaration}`"


def _unique_declaration(table: SqlTable, columns: list[str]) -> str:
    for definition in definitions(table.sql):
        if "UNIQUE" in definition.upper() and all(re.search(rf"\b{re.escape(c)}\b", definition) for c in columns):
            return definition
    return f"UNIQUE({', '.join(columns)})"


def compare_table(snapshot: dict, text: TextTable, sql: SqlTable) -> list[Finding]:
    """The requirement text of one table against the example SQL that creates it."""
    out: list[Finding] = []
    t = text.name

    def add(id_: str, category: str, summary: str, *evidence: str) -> None:
        out.append(_at(snapshot, text.requirement, id=id_, category=category, summary=summary, evidence=list(evidence)))

    for name, sc in sql.columns.items():
        if name not in text.columns:
            add(f"columns/{t}/{name}", "contradiction",
                f"`{t}.{name}` is in the example SQL, but the requirement text doesn't list it.", _sql(sc))
    for name, tc in text.columns.items():
        sc = sql.columns.get(name)
        if sc is None:
            add(f"columns/{t}/{name}", "contradiction",
                f"`{t}.{name}` is listed in the requirement text, but the example SQL doesn't create it.", _text(tc))
            continue
        evidence = (_text(tc), _sql(sc))
        if tc.primary_key != sc.primary_key:
            text_says = "calls" if tc.primary_key else "doesn't call"
            sql_says = "doesn't declare it one" if tc.primary_key else "declares it one"
            add(f"primary-key/{t}/{name}", "contradiction",
                f"The text {text_says} `{t}.{name}` a primary key, but the example SQL {sql_says}.", *evidence)
        if tc.foreign_key != sc.foreign_key:
            text_fk = f"a foreign key to `{tc.foreign_key}`" if tc.foreign_key else "no foreign key"
            sql_fk = f"a foreign key to `{sc.foreign_key}`" if sc.foreign_key else "no foreign key"
            add(f"foreign-key/{t}/{name}", "contradiction",
                f"For `{t}.{name}` the text gives {text_fk}, the example SQL {sql_fk}.", *evidence)
        if tc.optional and sc.notnull:
            add(f"notnull/{t}/{name}", "contradiction",
                f"The text calls `{t}.{name}` optional, but the example SQL declares it NOT NULL.", *evidence)
        elif not tc.optional and not sc.notnull and not sc.primary_key:
            add(f"nullable/{t}/{name}", "unstated",
                f"The text doesn't call `{t}.{name}` optional, but the example SQL lets it be NULL: is it required?",
                *evidence)
        if tc.blob and sc.type.upper() != "BLOB":
            add(f"type/{t}/{name}", "contradiction",
                f"The text says `{t}.{name}` is a BLOB, but the example SQL declares it {sc.type or 'without a type'}.",
                *evidence)
        if tc.unique and not sc.primary_key and not any(name in u for u in sql.unique):
            add(f"unique/{t}/{name}", "contradiction",
                f"The text says `{t}.{name}` is unique, but the example SQL has no UNIQUE constraint on it.", *evidence)
    for columns in sql.unique:
        if all(c in text.columns for c in columns) and not any(text.columns[c].unique for c in columns):
            if len(columns) == 1:
                what = f"`{t}.{columns[0]}` unique"
            else:
                what = "the combination of " + ", ".join(f"`{c}`" for c in columns) + f" unique in `{t}`"
            add(f"unique/{t}/{'+'.join(columns)}", "unstated",
                f"The example SQL makes {what}; the requirement text doesn't say so.",
                f"SQL: `{_unique_declaration(sql, columns)}`")
    return out


def consistency(sqls: dict[str, SqlTable]) -> list[Finding]:
    """Columns of the same name, and primary keys, declared differently across one document's example SQL."""
    out: list[Finding] = []
    by_document: dict[str, list[SqlTable]] = {}
    for table in sqls.values():
        by_document.setdefault(table.document, []).append(table)
    for document, tables in by_document.items():
        uses: dict[str, list[tuple[SqlTable, SqlColumn, bool]]] = {}
        for table in tables:
            for column in table.columns.values():
                if not column.primary_key:
                    uses.setdefault(column.name, []).append((table, column, [column.name] in table.unique))
        for name, used in uses.items():
            if len(used) > 1 and len({(c.notnull, unique) for _, c, unique in used}) > 1:
                out.append(Finding(
                    id=f"consistency/{document}/{name}", category="inconsistent", document=document,
                    summary=f"The example SQL declares `{name}` differently in different tables "
                            "(NOT NULL or UNIQUE in some, not in others).",
                    evidence=[f"`{t.name}`: `{c.declaration}`" + (" (UNIQUE)" if unique else "") for t, c, unique in used]))
        keys = [(t, c) for t in tables for c in t.columns.values() if c.primary_key and c.type.upper() == "INTEGER"]
        auto = [t for t, _ in keys if t.autoincrement]
        if auto and len(auto) < len(keys):
            out.append(Finding(
                id=f"consistency/{document}/autoincrement", category="inconsistent", document=document,
                summary=f"{len(auto)} of the {len(keys)} example tables declare their primary key AUTOINCREMENT "
                        "(so that ids are never reused); the others don't.",
                evidence=[f"`{t.name}`: `{c.declaration}`" for t, c in keys]))
    return out


def automatic_findings(snapshot: dict) -> list[Finding]:
    reqs = snapshot["requirements"]
    texts, sqls = text_tables(snapshot), sql_tables(snapshot)
    out: list[Finding] = []

    for name, text in texts.items():
        if name in sqls:
            out.extend(compare_table(snapshot, text, sqls[name]))
        else:
            out.append(_at(snapshot, text.requirement, id=f"example/{name}", category="missing",
                           summary=f"The requirement text defines `{name}`, but no example SQL creates it."))
    for name, sql in sqls.items():
        if name not in texts:
            out.append(_at(snapshot, sql.requirement, id=f"table/{name}", category="missing",
                           summary=f"The example SQL creates `{name}`, which no requirement text defines."))
    out.extend(consistency(sqls))

    for ref, by in snapshot["undefined_references"].items():
        documents = ", ".join(info["docnumber"] for info in snapshot["documents"].values())
        out.append(_at(snapshot, by[0], id=f"reference:{ref}", category="missing",
                       summary=f"`{ref}` is referred to, but none of the documents read ({documents}) defines it.",
                       evidence=[f"Referred to by `{ident}`" for ident in by]))

    for document, info in snapshot["documents"].items():
        for target, where in info.get("undefined_xrefs", {}).items():
            file = where[0].rsplit(":", 1)[0]
            out.append(Finding(id=f"xref:{document}:{target}", category="missing", document=document, file=file,
                               lines=[int(w.rsplit(":", 1)[1]) for w in where if w.startswith(file + ":")],
                               summary=f"`<<{target}>>` refers to an anchor that the document doesn't define.",
                               evidence=[f"At {w}" for w in where]))

    for ident, req in reqs.items():
        for i, example in enumerate(req["examples"], start=1):
            if not example["runs"]:
                out.append(_at(snapshot, ident, id=f"example-sql:{ident}:{i}", category="editorial",
                               summary=f"The example SQL at line {example['line']} doesn't run in SQLite: "
                                       f"{example['error']}."))

    for document in snapshot["documents"]:
        mine = {i: r for i, r in reqs.items() if r["document"] == document}
        descriptions: dict[str, list[str]] = {}
        for ident, req in mine.items():
            if req["kind"] in REQUIREMENT_KINDS and req["description"]:
                descriptions.setdefault(req["description"], []).append(ident)
        for description, idents in descriptions.items():
            if len(idents) > 1:
                slug = re.sub(r"[^a-z0-9]+", "-", description.lower()).strip("-")
                out.append(Finding(id=f"description/{document}/{slug}", category="editorial", document=document,
                                   summary=f"{len(idents)} requirements have the same description, “{description}”.",
                                   evidence=[f"`{ident}`" for ident in idents]))
        declares = any("gpkg_extensions" in part["text"] for r in mine.values() if r["kind"] in REQUIREMENT_KINDS
                       for part in r["parts"])
        if not declares:
            out.append(Finding(id=f"extension-declaration/{document}", category="missing", document=document,
                               summary="No requirement says which rows `gpkg_extensions` needs for this extension, "
                                       "or gives the extension a name."))

    targets = {t for r in reqs.values() if r["kind"] == "abstract-test" for t in r["metadata"].get("target", [])}
    for ident, req in reqs.items():
        if req["kind"] == "requirement" and ident not in targets:
            out.append(_at(snapshot, ident, id=f"abstract-test:{ident}", category="missing",
                           summary="No abstract test targets this requirement."))
    return out


def load_notes(path: Path) -> tuple[list[dict], dict[str, dict]]:
    """The findings from reading, and the notes on findings keyed by finding id."""
    if not path.is_file():
        return [], {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    notes: dict[str, dict] = {}
    for note in data.get("note", []):
        if "finding" not in note:
            raise ValueError(f"{path.name}: a [[note]] without `finding`")
        if note.get("status", "open") not in STATUSES:
            raise ValueError(f"{path.name}: note on {note['finding']}: status must be one of {sorted(STATUSES)}")
        if note["finding"] in notes:
            raise ValueError(f"{path.name}: two notes on {note['finding']}")
        notes[note["finding"]] = note
    return data.get("reading", []), notes


def reading_findings(entries: list[dict], repo: Path, snapshot: dict) -> list[Finding]:
    """Findings from reading, each located by looking up its quote in the clone of the specification."""
    out: list[Finding] = []
    for entry in entries:
        lacking = {"id", "category", "document", "file", "quote", "summary"} - entry.keys()
        if lacking:
            raise ValueError(f"notes: reading finding {entry.get('id', '?')} lacks {', '.join(sorted(lacking))}")
        if entry["category"] not in CATEGORIES:
            raise ValueError(f"notes: {entry['id']}: category must be one of {', '.join(CATEGORIES)}")
        if entry["document"] not in snapshot["documents"]:
            raise ValueError(f"notes: {entry['id']}: unknown document {entry['document']}")
        if (req := entry.get("requirement")) and req not in snapshot["requirements"]:
            raise ValueError(f"notes: {entry['id']}: unknown requirement {req}")
        path = repo / entry["file"]
        lines = []
        if path.is_file():
            text = path.read_text(encoding="utf-8-sig")
            lines = [n for n, line in enumerate(text.splitlines(), start=1) if entry["quote"] in line]
        out.append(Finding(id=entry["id"], category=entry["category"], document=entry["document"],
                           summary=entry["summary"], requirement=entry.get("requirement"), file=entry["file"],
                           lines=lines, evidence=[f"Text: “{entry['quote']}”"], source="reading",
                           quote_found=bool(lines)))
    return out


def collect(snapshot: dict, notes_path: Path, repo: Path) -> tuple[list[Finding], list[dict]]:
    """All findings in the order of the documents, with their notes; and the notes whose finding is gone."""
    reading, notes = load_notes(notes_path)
    findings = automatic_findings(snapshot) + reading_findings(reading, repo, snapshot)
    seen: set[str] = set()
    for f in findings:
        if f.id in seen:
            raise ValueError(f"two findings with the id {f.id}")
        seen.add(f.id)
        f.note = notes.get(f.id)
    stale = [note for finding_id, note in notes.items() if finding_id not in seen]
    documents = list(snapshot["documents"])
    order = {ident: i for i, ident in enumerate(snapshot["requirements"])}
    categories = list(CATEGORIES)
    findings.sort(key=lambda f: (documents.index(f.document), order.get(f.requirement or "", -1),
                                 categories.index(f.category), f.id))
    return findings, stale


def _prs_line(note: dict) -> str:
    """Our pull requests that address the finding, as Markdown links."""
    return ", ".join(f"[#{n}]({SPEC_REPO}/pull/{n})" for n in note.get("prs", []))


def _note_line(note: dict) -> str:
    status = note.get("status", "open")
    said = (f"{status}; " if status != "open" else "") + note.get("by", "unknown")
    where = f", {note['where']}" if note.get("where") else ""
    return f"Note ({said}{where}): {note.get('comment', '')}".rstrip(": ")


def render_markdown(snapshot: dict, findings: list[Finding], stale: list[dict]) -> str:
    commit = snapshot.get("commit_sha") or snapshot["commit"]

    def link(file: str, line: int | None = None) -> str:
        return f"{SPEC_REPO}/blob/{commit}/{file}" + (f"#L{line}" if line else "")

    def where(f: Finding) -> str:
        if f.source != "reading" or not f.file:
            return ""
        name = f.file.rsplit("/", 1)[-1]
        return " (" + ", ".join(f"[{name}:{n}]({link(f.file, n)})" for n in f.lines) + ")"

    def entry(f: Finding) -> list[str]:
        lines = [f"- **{f.category}** · {f.summary}{where(f)} <sub>`{f.id}`</sub>"]
        lines += [f"  - {e}" for e in f.evidence]
        if f.note and (f.note.get("comment") or f.note.get("status", "open") != "open"):
            lines.append(f"  - {_note_line(f.note)}")
        if f.note and f.note.get("prs"):
            lines.append(f"  - Addressed in {_prs_line(f.note)}")
        return lines

    open_ = [f for f in findings if f.status not in SET_ASIDE and f.quote_found is not False]
    aside = [f for f in findings if f.status in SET_ASIDE and f.quote_found is not False]
    changed = [f for f in findings if f.quote_found is False]
    names = ", ".join(f"OGC {info['docnumber']}" for info in snapshot["documents"].values())
    out = [
        f"# Findings on the text of {names}",
        "",
        f"Generated by `uv run python -m gpkg_portrayal.findings` from `opengeospatial/geopackage` "
        f"{snapshot['branch']} @ [{snapshot['commit']}]({SPEC_REPO}/tree/{commit})"
        + (" with uncommitted changes" if snapshot.get("uncommitted_changes") else "") + ". Don't edit it by hand.",
        "",
        ("Automatic findings compare each requirement's text with the example SQL that follows it, and check "
         "references, abstract tests and the extension declaration. The requirement text is what is checked; "
         "the example SQL is shown as an example. Findings from reading, and notes on findings, are kept in "
         "[findings/notes.toml](../findings/notes.toml). These are proposals for the GeoPackage SWG, not decisions."),
        "",
        "| Category | What it means | Open | Set aside |",
        "|---|---|---|---|",
    ]
    for category, meaning in CATEGORIES.items():
        n_open = sum(f.category == category for f in open_)
        n_aside = sum(f.category == category for f in aside)
        out.append(f"| {category} | {meaning} | {n_open} | {n_aside} |")

    for document, info in snapshot["documents"].items():
        mine = [f for f in open_ if f.document == document]
        if not mine:
            continue
        out += ["", f"## OGC {info['docnumber']}: {info['title']}"]
        groups: dict[str | None, list[Finding]] = {}
        for f in mine:
            groups.setdefault(f.requirement, []).append(f)
        for requirement, group in groups.items():
            if requirement is None:
                out += ["", "### Whole document", ""]
            else:
                req = snapshot["requirements"][requirement]
                description = f": {req['description']}" if req["description"] else ""
                out += ["", f"### [{requirement}]({link(req['file'], req['line'])}){description}", ""]
            for f in group:
                out += entry(f)

    if aside:
        out += ["", "## Set aside", "",
                "Findings marked `intended` or `explained` in the notes, with who said so.", ""]
        for f in aside:
            out += entry(f)
    if changed:
        out += ["", "## Text changed since noted", "",
                ("The quote of these findings from reading is no longer in the text: check whether they were "
                 "resolved, then update or remove them in the notes."), ""]
        for f in changed:
            out += entry(f)
    if stale:
        out += ["", "## Notes on findings that no longer appear", "",
                "The text changed, or the check did: remove these notes or move them to the right finding.", ""]
        out += [f"- `{note['finding']}`: {_note_line(note)}" for note in stale]
    return "\n".join(out) + "\n"


def to_json(snapshot: dict, findings: list[Finding], stale: list[dict]) -> dict:
    return {
        "branch": snapshot["branch"],
        "commit": snapshot["commit"],
        "findings": [{**asdict(f), "status": f.status} for f in findings],
        "stale_notes": stale,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--repo", type=Path, default=ROOT.parent / "geopackage",
                        help="clone of opengeospatial/geopackage, for the quotes (default: ../geopackage)")
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    parser.add_argument("--notes", type=Path, default=NOTES)
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument("--json", type=Path, default=JSON_OUT)
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):  # the Windows console is not UTF-8 by default
        sys.stdout.reconfigure(encoding="utf-8")

    snapshot = load_snapshot(args.snapshot)
    head = subprocess.run(["git", "-C", str(args.repo), "rev-parse", "HEAD"],
                          check=False, capture_output=True, text=True).stdout.strip()
    if head and snapshot.get("commit_sha") and head != snapshot["commit_sha"]:
        print(f"warning: the clone is at {head[:7]}, the snapshot at {snapshot['commit']}: "
              "quotes are looked up in the clone; run tools/extract_requirements.py first", file=sys.stderr)
    findings, stale = collect(snapshot, args.notes, args.repo)

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_markdown(snapshot, findings, stale), encoding="utf-8", newline="\n")
    args.json.write_text(json.dumps(to_json(snapshot, findings, stale), indent=1, ensure_ascii=False) + "\n",
                         encoding="utf-8", newline="\n")

    open_ = [f for f in findings if f.status not in SET_ASIDE and f.quote_found is not False]
    counts = ", ".join(f"{sum(f.category == c for f in open_)} {c}" for c in CATEGORIES)
    aside = sum(f.status in SET_ASIDE and f.quote_found is not False for f in findings)
    changed = sum(f.quote_found is False for f in findings)
    print(f"{len(open_)} open ({counts}); {aside} set aside; {changed} with text changed; {len(stale)} stale notes")
    print(f"-> {args.report}\n-> {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
