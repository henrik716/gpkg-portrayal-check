"""Write the example tables of 24-050 and 24-049, one file per table, from an example's transcription.

Usage: uv run python -m gpkg_portrayal.spec_examples [24-010-compusult] [--repo ../geopackage] [--check]

Each [[spec_table]] in example.toml becomes `sections/examples/<table>.adoc` in its document: an AsciiDoc table
with the rows of the example GeoPackage that build.py makes from examples.sql, under the anchor the document
refers to. The clause files include each file next to its table's requirement. A table's note goes into its
caption, and its about into a paragraph before it. A BLOB is written as what the figure shows of it ([blob] in
example.toml, or blob.<column> of the [[spec_table]] where the example replaces it), never as the placeholder
that stands in for it. A [[spec_table]]'s prefix rewrites the start of text values, its suffix (column → text) is
appended to that column's text values, and its null (a list of columns) writes those columns as NULL; say so in its
note, and set adapted, which makes the caption say "adapted from". A table too wide for the page
is written as several tables, one per entry in parts, each after the first captioned by its line in continued. Where the computed column widths leave a word wider
than its column, cols sets them. With --check nothing is written, and the exit status is 1 if a file would change.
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

FOLDER = "sections/examples"
REPO = "henrik716/gpkg-portrayal-check"


def blob_text(meta: dict, table: str, column: str, row_id, replaced: dict | None = None) -> str:
    for described in ((replaced or {}).get(column) or {}, meta.get("blob", {}).get(f"{table}.{column}") or {}):
        size = described.get("sizes", {}).get(str(row_id))
        if size is not None:
            kind = described.get("kind", "")
            return f"BLOB ({kind}, {size} bytes)" if kind else f"BLOB ({size} bytes)"
    raise ValueError(f"{table}.{column}, row {row_id}: a BLOB that [blob] in example.toml doesn't describe")


def cell(value) -> str:
    if value is None:
        return "_NULL_"
    if isinstance(value, str):
        if value.startswith(("http://", "https://", "file:")):
            return f"`+{value}+`"  # literal monospace: no link to a server that may be gone
        return value.replace("|", "\\|")
    return str(value)


def rewrite(value, prefixes: dict[str, str]):
    """value with the first matching prefix replaced; values that aren't text, or match none, unchanged."""
    if isinstance(value, str):
        for old, new in prefixes.items():
            if value.startswith(old):
                return new + value[len(old):]
    return value


def adapt(column: str, value, spec: dict):
    """value as a [[spec_table]] shows it: NULL for its null columns, else its prefix rewritten and its suffix added."""
    if column in spec.get("null", []):
        return None
    value = rewrite(value, spec.get("prefix") or {})
    suffix = (spec.get("suffix") or {}).get(column)
    return value + suffix if suffix and isinstance(value, str) else value


def widths(rows: list[list[str]]) -> str:
    longest = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return ",".join(str(min(12, max(1, round(n / 6)))) for n in longest)


def table_rows(conn: sqlite3.Connection, meta: dict, spec: dict, columns: list[str]) -> list[list[str]]:
    t = spec["table"]
    names = ", ".join(f'"{c}"' for c in columns)
    rows = []
    for record in conn.execute(f'SELECT rowid, {names} FROM "{t}" ORDER BY rowid'):
        row_id = record[columns.index("id") + 1] if "id" in columns else record[0]
        rows.append([blob_text(meta, t, c, row_id, spec.get("blob")) if isinstance(v, bytes)
                     else cell(adapt(c, v, spec))
                     for c, v in zip(columns, record[1:], strict=True)])
    return rows


def parts(spec: dict) -> list[list[str]]:
    """The column lists of the tables a [[spec_table]] is written as: its parts, or all its columns in one.

    A table too wide for the page is split into parts (each starting with a column that names the row); together
    they show exactly its columns, and each part after the first has a line in continued."""
    split = spec.get("parts")
    if not split:
        return [spec["columns"]]
    if {c for part in split for c in part} != set(spec["columns"]):
        raise ValueError(f"the parts of {spec['table']} don't show exactly its columns")
    if len(spec.get("continued", [])) != len(split) - 1:
        raise ValueError(f"{spec['table']}: one continued line for each part after the first")
    return split


def table_adoc(conn: sqlite3.Connection, meta: dict, spec: dict) -> list[str]:
    t = spec["table"]
    figure = ("adapted from " if spec.get("adapted") else "") + f"<<OGC24-010>>, Figure {spec['figure']}"
    shown = figure + (", an excerpt" if spec.get("excerpt") else "")
    if spec.get("note"):
        shown += f"; {spec['note']}"
    lines = [*([spec["about"], ""] if spec.get("about") else [])]
    for n, columns in enumerate(parts(spec)):
        rows = table_rows(conn, meta, spec, columns)
        if n == 0:
            anchor, caption = spec["anchor"], f".`{t}` of an RBT GeoPackage produced by Compusult ({shown})"
        else:
            anchor = f"{spec['anchor']}-{n + 1}"
            caption = f".`{t}` of an RBT GeoPackage produced by Compusult, continued: {spec['continued'][n - 1]} ({figure})"
        lines += [
            *([""] if n else []),
            f"[[{anchor}]]",
            caption,
            f'[cols="{spec.get("cols") if n == 0 and spec.get("cols") else widths([columns, *rows])}",options="header"]',
            "|===",
            " ".join(f"|`{c}`" for c in columns),
            *[" ".join(f"|{v}" for v in row) for row in rows],
            "|===",
        ]
    return lines


def examples(name: str, snapshot: dict | None = None) -> dict[str, str]:
    """The text of each example file, keyed by its path under spec/ (document/sections/examples/table.adoc)."""
    folder = EXAMPLES / name
    meta = load_example(folder)
    out: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as tmp:
        gpkg = build_example(folder, Path(tmp) / f"{name}.gpkg", snapshot or load_snapshot())
        with closing(sqlite3.connect(gpkg)) as conn:
            for spec in meta["spec_table"]:
                path = f"{spec['document']}/{FOLDER}/{spec['table']}.adoc"
                if path in out:
                    raise ValueError(f"two [[spec_table]] entries write {path}")
                lines = [f"// Generated from examples/{name} in {REPO} (gpkg_portrayal.spec_examples).",
                         "", *table_adoc(conn, meta, spec)]
                out[path] = "\n".join(lines) + "\n"
    return out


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
    for relative, text in examples(args.example).items():
        path = args.repo / "spec" / relative
        if path.is_file() and path.read_text(encoding="utf-8").replace("\r\n", "\n") == text:
            print(f"unchanged: {path}")
            continue
        changed.append(path)
        if args.check:
            print(f"would change: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote: {path}")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
