"""Write the informative annex "Implementation examples" of 24-050 and 24-049 from an example's transcription.

Usage: uv run python -m gpkg_portrayal.spec_examples [24-010-compusult] [--repo ../geopackage] [--check]

Each document gets `sections/ab-implementations.adoc`: [annex] intro (and blobs, where a table has a BLOB
column), then one AsciiDoc table per [[spec_table]] in example.toml, with the rows of the example GeoPackage that
build.py makes from examples.sql, under the anchor the document refers to. A table's note goes into its caption,
and its about into a paragraph before it. A BLOB is written as what the figure shows of it ([blob] in example.toml), never as the placeholder
that stands in for it. With --check nothing is written, and the exit status is 1 if a file would change.
"""

from __future__ import annotations

import argparse
import io
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from gpkg_portrayal.build import EXAMPLES, ROOT, build_example
from gpkg_portrayal.examples import load_example
from gpkg_portrayal.spec_model import load_snapshot

ANNEX = "sections/ab-implementations.adoc"
REPO = "henrik716/gpkg-portrayal-check"


def blob_text(meta: dict, table: str, column: str, row_id) -> str:
    described = meta.get("blob", {}).get(f"{table}.{column}")
    size = (described or {}).get("sizes", {}).get(str(row_id))
    if size is None:
        raise ValueError(f"{table}.{column}, row {row_id}: a BLOB that [blob] in example.toml doesn't describe")
    kind = described.get("kind", "")
    return f"BLOB ({kind}, {size} bytes)" if kind else f"BLOB ({size} bytes)"


def cell(value) -> str:
    if value is None:
        return "_NULL_"
    if isinstance(value, str):
        if value.startswith(("http://", "https://", "file:")):
            return f"`+{value}+`"  # literal monospace: no link to a server that may be gone
        return value.replace("|", "\\|")
    return str(value)


def widths(rows: list[list[str]]) -> str:
    longest = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return ",".join(str(min(12, max(1, round(n / 6)))) for n in longest)


def table_adoc(conn: sqlite3.Connection, meta: dict, spec: dict) -> list[str]:
    t, columns = spec["table"], spec["columns"]
    names = ", ".join(f'"{c}"' for c in columns)
    rows = []
    for record in conn.execute(f'SELECT rowid, {names} FROM "{t}" ORDER BY rowid'):
        row_id = record[columns.index("id") + 1] if "id" in columns else record[0]
        rows.append([blob_text(meta, t, c, row_id) if isinstance(v, bytes) else cell(v)
                     for c, v in zip(columns, record[1:], strict=True)])
    shown = f"OGC 24-010, Figure {spec['figure']}" + (", an excerpt" if spec.get("excerpt") else "")
    if spec.get("note"):
        shown += f"; {spec['note']}"
    return [
        *([spec["about"], ""] if spec.get("about") else []),
        f"[[{spec['anchor']}]]",
        f".`{t}` of an RBT GeoPackage produced by Compusult ({shown})",
        f'[cols="{widths([columns, *rows])}",options="header"]',
        "|===",
        " ".join(f"|`{c}`" for c in columns),
        *[" ".join(f"|{v}" for v in row) for row in rows],
        "|===",
    ]


def annexes(name: str, snapshot: dict | None = None) -> dict[str, str]:
    """The annex of each document, keyed by document (the folder under spec/)."""
    folder = EXAMPLES / name
    meta = load_example(folder)
    annex = meta["annex"]
    with_blobs = {spec["document"] for spec in meta["spec_table"]
                  if any(f"{spec['table']}.{c}" in meta.get("blob", {}) for c in spec["columns"])}
    out: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        gpkg = build_example(folder, Path(tmp) / f"{name}.gpkg", snapshot or load_snapshot())
        with closing(sqlite3.connect(gpkg)) as conn:
            for spec in meta["spec_table"]:
                document = spec["document"]
                intro = annex["intro"] + (f" {annex['blobs']}" if document in with_blobs and annex.get("blobs") else "")
                lines = out.setdefault(document, [
                    f"// Generated from examples/{name} in {REPO} (gpkg_portrayal.spec_examples).",
                    "",
                    '[appendix,obligation="informative"]',
                    "[[annex-implementations]]",
                    f"== {annex['title']}",
                    "",
                    intro,
                ])
                lines += ["", *table_adoc(conn, meta, spec)]
    return {document: "\n".join(lines) + "\n" for document, lines in out.items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("example", nargs="?", default="24-010-compusult", help="a folder under examples/")
    parser.add_argument("--repo", type=Path, default=ROOT.parent / "geopackage",
                        help="clone of opengeospatial/geopackage (default: ../geopackage)")
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if a file would change")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    changed = []
    for document, text in annexes(args.example).items():
        path = args.repo / "spec" / document / ANNEX
        if path.is_file() and path.read_text(encoding="utf-8").replace("\r\n", "\n") == text:
            print(f"unchanged: {path}")
            continue
        changed.append(path)
        if args.check:
            print(f"would change: {path}")
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote: {path}")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
