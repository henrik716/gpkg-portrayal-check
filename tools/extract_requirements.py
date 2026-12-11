"""Snapshot the requirement text of OGC 24-050 (and 24-049, which it refers to) for the checks and the pages.

Usage: uv run tools/extract_requirements.py [path to opengeospatial/geopackage] [--spec NAME ...]

For each document under spec/<NAME>/ (by default styling and semantic-annotations), this follows the
include:: lines of the main document and of the files it includes, skips commented-out text, and reads the
requirement, recommendation, permission, requirements-class, conformance-class and abstract-test blocks. It writes
src/gpkg_portrayal/requirements.json: for each identifier, its file, line, section, the `part::` texts with
the table columns their bullet lists name, the example SQL that follows it (run in an in-memory SQLite
database, with the tables and columns that result), and the identifiers it refers to. Identifiers that
are referred to but defined in none of the documents read are listed separately.

The snapshot only records what the text says. Comparing the parts with the example SQL, or with a
GeoPackage, is left to the checks that read it.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "gpkg_portrayal" / "requirements.json"
DEFAULT_SPECS = ["styling", "semantic-annotations"]

# Metanorma block style -> the kind recorded in the snapshot
BLOCK_KINDS = {
    "requirements_class": "requirements-class",
    "conformance_class": "conformance-class",
    "recommendation": "recommendation",
    "abstract_test": "abstract-test",
    "requirement": "requirement",
    "permission": "permission",
}
BLOCK_START = re.compile(r"^\[(" + "|".join(BLOCK_KINDS) + r")\b[^\]]*\]$")
EXAMPLE_DELIMITER = re.compile(r"^={4,}$")
COMMENT_DELIMITER = re.compile(r"^/{4,}$")
LISTING_DELIMITER = re.compile(r"^(?:-{4,}|\.{4,})$")
HEADING = re.compile(r"^={2,6}\s+(\S.*)$")
SOURCE_SQL = re.compile(r"^\[source,\s*sql\b[^\]]*\]$", re.IGNORECASE)
METADATA_KEY = re.compile(r"^([A-Za-z][\w-]*)::(?:\s+(.*))?$")
BULLET = re.compile(r"^\s*[*-]\s+(.*)$")
COLUMN_NAME = re.compile(r"^`([^`]+)`\s*,\s*")
TABLE_MENTION = re.compile(r"`(\w+)`\s+table\b")
REFERENCE = re.compile(r"(?:https?://[^\s`<>\[\]]+?)?/(?:req|rec|per|conf)/[\w./-]*\w")
ATTRIBUTE = re.compile(r"^:([\w-]+):\s*(.*)$")
INCLUDE = re.compile(r"^include::([^\[]+)\[.*\]$")
ANCHOR = re.compile(r"\[\[\[?([A-Za-z_][\w:.-]*)(?:,[^\]]*)?\]\]")  # [[id]], [[id,label]], [[[bibitem,...]]]
XREF = re.compile(r"<<([A-Za-z_][\w:.-]*)(?:,[^>]*)?>>")  # <<id>>, <<id,text>>

Line = tuple[int, str]  # (line number in the file, text without trailing whitespace)


def read_lines(path: Path) -> list[Line]:
    """The lines of an AsciiDoc file without comments: `////` blocks and `//` lines (outside listings)."""
    out: list[Line] = []
    comment: str | None = None  # the delimiter of the comment block we are in
    listing: str | None = None  # the delimiter of the listing or literal block we are in
    for n, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        line = raw.rstrip()
        if comment is not None:
            if line == comment:
                comment = None
            continue
        if listing is None:
            if COMMENT_DELIMITER.match(line):
                comment = line
                continue
            if line.startswith("//"):
                continue
            if LISTING_DELIMITER.match(line):
                listing = line
        elif line == listing:
            listing = None
        out.append((n, line))
    return out


def included_files(parent: Path, target: str) -> list[Path]:
    """The file an include:: line names (relative to the file it's in), then the files that one includes, and so on.

    A nested file is read as a file of its own, after the one that includes it, not in its place: enough for the
    anchors it holds (such as the example tables in sections/examples/), not for requirements inside it."""
    included = parent.parent / target
    if not included.is_file():
        print(f"warning: {parent.name} includes {target}, which does not exist", file=sys.stderr)
        return []
    files = [included]
    for _, line in read_lines(included):
        if m := INCLUDE.match(line):
            files += included_files(included, m[1])
    return files


def read_document(spec_dir: Path) -> tuple[dict, list[Path]]:
    """The main document's title and attributes, and the files it includes (in order, commented ones left out)."""
    mains = [p for p in sorted(spec_dir.glob("*.adoc")) if ":docnumber:" in p.read_text(encoding="utf-8-sig")]
    if len(mains) != 1:
        raise SystemExit(f"expected one main document (with :docnumber:) in {spec_dir}, found {len(mains)}")
    main = mains[0]
    title, attributes, files = None, {}, []
    for _, line in read_lines(main):
        if line.startswith("= ") and title is None:
            title = line[2:].strip()
        elif m := ATTRIBUTE.match(line):
            attributes[m[1]] = m[2].strip()
        elif m := INCLUDE.match(line):
            files += included_files(main, m[1])
    info = {
        "main": main.name,
        "title": title,
        "docnumber": attributes.get("docnumber"),
        "edition": attributes.get("edition"),
        "status": attributes.get("status"),
        "external_id": attributes.get("external-id"),
    }
    return info, files


def join_text(lines: list[str]) -> str:
    lines = [line.strip() for line in lines if line.strip()]
    # Tables and other block content keep their line breaks; prose lines are one paragraph.
    if any(line.startswith(("|", ".", "[")) for line in lines):
        return "\n".join(lines)
    return " ".join(lines)


def column_names(item: str) -> tuple[list[str], str]:
    """Split a bullet such as "`width`, `height`, optional parameters" into its column names and its text."""
    names, rest = [], item
    while m := COLUMN_NAME.match(rest):
        names.append(m[1])
        rest = rest[m.end():]
    return names, rest.strip()


def parse_part(lines: list[str]) -> dict:
    prose: list[str] = []
    items: list[str] = []
    in_list = False
    for line in lines:
        if not line.strip():
            in_list = False
        elif m := BULLET.match(line):
            items.append(m[1].strip())
            in_list = True
        elif in_list:  # a line right after a list item continues it
            items[-1] += " " + line.strip()
        else:
            prose.append(line)
    part: dict = {"text": join_text(prose)}
    if items:
        part["items"] = items
    columns = []
    for item in items:
        names, text = column_names(item)
        if names:
            columns.append({"names": names, "text": text})
    if columns:
        if table := TABLE_MENTION.search(part["text"]):
            part["table"] = table[1]
        part["columns"] = columns
    return part


def parse_block(kind: str, body: list[Line]) -> dict:
    """A requirement-style block: its `key:: value` metadata, with continuation lines and `+ -- ... --` blocks."""
    entries: list[dict] = []
    in_open_block = False
    for n, line in body:
        if line == "[%metadata]":
            continue
        if not in_open_block and (m := METADATA_KEY.match(line)):
            entries.append({"key": m[1], "line": n, "lines": [m[2] or ""]})
        elif not entries or line == "+":
            continue
        elif line == "--":
            in_open_block = not in_open_block
        else:
            entries[-1]["lines"].append(line)

    block: dict = {"kind": kind, "identifier": None, "identifier_key": None, "line": None, "description": None,
                   "parts": []}
    metadata: dict[str, list[str]] = {}
    references: list[str] = []
    for entry in entries:
        key, lines = entry["key"], entry["lines"]
        if key == "identifier" or (key == "label" and block["identifier"] is None):
            # older Metanorma documents give the identifier as `label::`; 24-049's requirements class does
            block["identifier"], block["line"] = lines[0].strip(), entry["line"]
            block["identifier_key"] = key
            continue
        for line in lines:
            references.extend(r for r in REFERENCE.findall(line) if r not in references)
        if key == "description":
            block["description"] = join_text(lines)
        elif key == "part":
            block["parts"].append(parse_part(lines))
        else:
            metadata.setdefault(key, []).append("\n".join(line.strip() for line in lines if line.strip()))
    block["references"] = [r for r in references if r != block["identifier"]]
    block["metadata"] = metadata
    return block


def run_sql(sql: str) -> dict:
    """Run example SQL in an empty in-memory database and describe the tables it creates."""
    con = sqlite3.connect(":memory:")
    try:
        con.executescript(sql)
    except sqlite3.Error as e:
        return {"runs": False, "error": str(e)}
    tables = {}
    names = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid")]
    for name in names:
        quoted = '"' + name.replace('"', '""') + '"'
        columns = [{"name": r[1], "type": r[2], "notnull": bool(r[3]), "default": r[4], "pk": r[5]}
                   for r in con.execute(f"PRAGMA table_info({quoted})")]
        foreign_keys = [{"column": r[3], "table": r[2], "to": r[4]}
                        for r in con.execute(f"PRAGMA foreign_key_list({quoted})")]
        unique = []
        for _, index, is_unique, origin, *_ in con.execute(f"PRAGMA index_list({quoted})"):
            if is_unique and origin == "u":  # UNIQUE constraints, on a column or on the table
                unique.append([r[2] for r in con.execute(f'PRAGMA index_info("{index}")')])
        tables[name] = {"columns": columns, "foreign_keys": foreign_keys, "unique": unique}
    con.close()
    return {"runs": True, "tables": tables}


def retry_in_context(requirements: dict[str, dict]) -> None:
    """Queries and views that name tables other examples create don't run in an empty database. Try each
    such example again, in order, in a database holding the tables every example that creates one makes; the
    ones that then run are marked `in_context`. (Queries with parameters run with the parameters unbound.)"""
    examples = [e for r in requirements.values() for e in r["examples"]]
    failed = [e for e in examples if not e["runs"] and "no such" in e.get("error", "")]
    if not failed:
        return
    con = sqlite3.connect(":memory:")
    try:
        for e in examples:
            if e["runs"] and e["tables"]:
                con.executescript(e["sql"])
        for e in examples:
            if e["runs"] and not e["tables"] or e in failed:
                try:
                    con.executescript(e["sql"])
                except sqlite3.Error:
                    continue
                if e in failed:
                    e.pop("error", None)
                    e.update({"runs": True, "tables": {}, "in_context": True})
    finally:
        con.close()


def parse_file(path: Path, rel: str) -> list[dict]:
    """The blocks of one file, each with the section it is in and the example SQL that follows it."""
    lines = read_lines(path)
    blocks: list[dict] = []
    section = None
    attach_to = None  # the block that example SQL found now belongs to
    i = 0
    while i < len(lines):
        n, line = lines[i]
        if m := HEADING.match(line):
            section, attach_to = m[1].strip(), None
        elif (m := BLOCK_START.match(line)) and i + 1 < len(lines) and EXAMPLE_DELIMITER.match(lines[i + 1][1]):
            delimiter, k = lines[i + 1][1], i + 2
            while k < len(lines) and lines[k][1] != delimiter:
                k += 1
            block = parse_block(BLOCK_KINDS[m[1]], lines[i + 2:k])
            block.update(file=rel, section=section, examples=[])
            blocks.append(block)
            attach_to = block
            i = k + 1
            continue
        elif SOURCE_SQL.match(line) and i + 1 < len(lines) and LISTING_DELIMITER.match(lines[i + 1][1]):
            title = None
            for _, before in reversed(lines[max(0, i - 3):i]):
                if before.startswith(".") and not before.startswith(".."):
                    title = before[1:].strip()
                    break
                if not before.startswith("["):
                    break
            delimiter, k = lines[i + 1][1], i + 2
            while k < len(lines) and lines[k][1] != delimiter:
                k += 1
            sql = "\n".join(text for _, text in lines[i + 2:k])
            if attach_to is not None:
                attach_to["examples"].append({"title": title, "line": n, "sql": sql, **run_sql(sql)})
            else:
                print(f"warning: {rel}:{n}: example SQL that follows no requirement", file=sys.stderr)
            i = k + 1
            continue
        i += 1
    return blocks


def undefined_xrefs(repo: Path, files: list[Path]) -> dict[str, list[str]]:
    """Cross-references (`<<id>>`) in the document's files whose anchor none of its files defines, with where
    each is made. Commented-out text doesn't count."""
    anchors: set[str] = set()
    xrefs: dict[str, list[str]] = {}
    for f in files:
        rel = f.relative_to(repo).as_posix()
        for n, line in read_lines(f):
            anchors.update(ANCHOR.findall(line))
            for target in XREF.findall(line):
                xrefs.setdefault(target, []).append(f"{rel}:{n}")
    return {target: where for target, where in xrefs.items() if target not in anchors}


def extract(repo: Path, specs: list[str]) -> dict:
    documents: dict[str, dict] = {}
    requirements: dict[str, dict] = {}
    duplicates: list[dict] = []
    for name in specs:
        info, files = read_document(repo / "spec" / name)
        info["files"] = [f.relative_to(repo).as_posix() for f in files]
        info["undefined_xrefs"] = undefined_xrefs(repo, files)
        documents[name] = info
        for f in files:
            rel = f.relative_to(repo).as_posix()
            for block in parse_file(f, rel):
                ident = block.pop("identifier")
                if not ident:
                    print(f"warning: {rel}: a {block['kind']} block without an identifier", file=sys.stderr)
                    continue
                if ident in requirements:
                    duplicates.append({"identifier": ident, "file": rel, "line": block["line"]})
                    continue
                requirements[ident] = {
                    "document": name, "kind": block["kind"], "file": rel, "line": block["line"],
                    "section": block["section"], "description": block["description"], "parts": block["parts"],
                    "examples": block["examples"], "references": block["references"], "metadata": block["metadata"],
                }
                if block["identifier_key"] != "identifier":
                    requirements[ident]["identifier_key"] = block["identifier_key"]
    retry_in_context(requirements)
    undefined: dict[str, list[str]] = {}
    for ident, req in requirements.items():
        for ref in req["references"]:
            if ref not in requirements:
                undefined.setdefault(ref, []).append(ident)
    return {"documents": documents, "requirements": requirements,
            "undefined_references": undefined, "duplicate_identifiers": duplicates}


def git_state(repo: Path, specs: list[str]) -> dict:
    git = ["git", "-C", str(repo)]

    def run(*args: str) -> str:
        return subprocess.run([*git, *args], check=False, capture_output=True, text=True).stdout.strip()

    branch = run("branch", "--show-current")
    if not branch:  # a detached worktree, such as one made from origin/main: name the remote branch it is on
        remote = run("branch", "-r", "--points-at", "HEAD", "--format=%(refname:short)").split()
        branch = next((r for r in remote if r.endswith("/main")), remote[0] if remote else "detached")
    dirty = bool(run("status", "--porcelain", "--", *(f"spec/{name}" for name in specs)))
    return {"branch": branch, "commit": run("rev-parse", "--short", "HEAD"), "commit_sha": run("rev-parse", "HEAD"),
            "uncommitted_changes": dirty}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("repo", nargs="?", type=Path, default=ROOT.parent / "geopackage",
                        help="clone of opengeospatial/geopackage (default: ../geopackage)")
    parser.add_argument("--spec", action="append", dest="specs", metavar="NAME",
                        help=f"folder under spec/ to read; repeatable (default: {' '.join(DEFAULT_SPECS)})")
    parser.add_argument("--out", type=Path, default=OUT, help="where to write the snapshot")
    args = parser.parse_args(argv)
    specs = args.specs or DEFAULT_SPECS
    if isinstance(sys.stdout, io.TextIOWrapper):  # the Windows console is not UTF-8 by default
        sys.stdout.reconfigure(encoding="utf-8")

    snapshot = {**git_state(args.repo, specs), **extract(args.repo, specs)}
    args.out.write_text(json.dumps(snapshot, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    for name, info in snapshot["documents"].items():
        counts: dict[str, int] = {}
        for req in snapshot["requirements"].values():
            if req["document"] == name:
                counts[req["kind"]] = counts.get(req["kind"], 0) + 1
        summary = ", ".join(f"{count} {kind}" for kind, count in counts.items()) or "no blocks"
        print(f"{info['docnumber']} ({name}): {summary}")
    for ident, req in snapshot["requirements"].items():
        for example in req["examples"]:
            if not example["runs"]:
                print(f"example SQL of {ident} does not run: {example['error']}")
    for ref, by in snapshot["undefined_references"].items():
        print(f"referred to but not defined: {ref} (by {', '.join(by)})")
    for name, info in snapshot["documents"].items():
        for target, where in info["undefined_xrefs"].items():
            print(f"{name}: <<{target}>> has no anchor ({', '.join(where)})")
    for dup in snapshot["duplicate_identifiers"]:
        print(f"defined twice: {dup['identifier']} ({dup['file']}:{dup['line']})")
    dirty = " (with uncommitted changes)" if snapshot["uncommitted_changes"] else ""
    print(f"{snapshot['branch']} @ {snapshot['commit']}{dirty} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
