"""Describe a GeoPackage that can't be shared: its portrayal rows, what its BLOBs hold, and the validator's results.

Usage: uv run python -m gpkg_portrayal.describe [24-010-compusult] [--check]

Each [[described]] entry in an example's example.toml names a GeoPackage on this machine (git-ignored, such as
data/RBT_Europe.gpkg) and a Markdown file in the example's folder. This reads the GeoPackage and writes that
file: the entry's intro, how many of its BLOBs have a size the figures show ([blob] in example.toml), the
validator's results, the rows of the portrayal tables with what each BLOB holds, and what it answers of the
example's [[question]]s. The report and the examples page include the file (`include` in example.toml), so they
can be built without the GeoPackage. With --check nothing is written, and the exit status is 1 if a file would
change; a GeoPackage that isn't there is skipped with a note.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sqlite3
import sys
import zipfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from gpkg_portrayal.build import EXAMPLES, ROOT
from gpkg_portrayal.examples import load_example
from gpkg_portrayal.spec_model import load_snapshot
from gpkg_portrayal.validate import OUTCOMES, Result, describe_font_blob, png_size, validate

MAX_LISTED = 6


def code(value) -> str:
    return f"`{value}`"


def short(value: str, keep: int = 48) -> str:
    """A long value cut down to its end, which is where paths and URLs differ, from a `/` where there is one."""
    if len(value) <= keep + 8:
        return value
    tail = value[-keep:]
    return "…" + (tail[tail.index("/"):] if "/" in tail[:-1] else tail)


def listed(items: list[str], limit: int = MAX_LISTED) -> str:
    return ", ".join(items[:limit]) + (f" and {len(items) - limit} more" if len(items) > limit else "")


def unwrap(data: bytes) -> bytes:
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def zip_names(data: bytes) -> list[str] | None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return [n for n in z.namelist() if not n.endswith("/")]
    except zipfile.BadZipFile:
        return None


class Reader:
    def __init__(self, gpkg: Path):
        self.conn = sqlite3.connect(f"{gpkg.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        self.tables = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def rows(self, sql: str, params: tuple = ()) -> list[tuple]:
        return self.conn.execute(sql, params).fetchall()

    def close(self) -> None:
        self.conn.close()


# --- the parts of the section ---

def matching_sizes(r: Reader, meta: dict) -> str:
    """How many BLOBs have a size that the figures show for the same column."""
    total = matched = 0
    per_column = []
    for key, described in meta.get("blob", {}).items():
        table, column = key.split(".")
        if table not in r.tables:
            continue
        sizes = set(described.get("sizes", {}).values())
        found = [n for (n,) in r.rows(f'SELECT length("{column}") FROM "{table}" WHERE "{column}" IS NOT NULL')]
        hits = sum(n in sizes for n in found)
        total, matched = total + len(found), matched + hits
        per_column.append(f"{code(key)} {hits} of {len(found)}")
    return (f"**Same run as the figures.** {matched} of the {total} BLOBs in its portrayal tables have a size, to "
            f"the byte, that the figures show for the same column ({'; '.join(per_column)}).")


def results_part(results: list[Result], snapshot: dict) -> list[str]:
    counts = Counter(r.outcome for r in results)
    out = [(f"**Validator results.** Checked against `opengeospatial/geopackage` {snapshot['branch']} at "
            f"{snapshot['commit']}: " + ", ".join(f"{counts[o]} {o}" for o in OUTCOMES if counts[o])
            + ". All but *holds*:"), ""]
    for res in results:
        if res.outcome == "holds":
            continue
        part = f" part {res.part}" if res.part else ""
        line = f"- *{res.outcome}*: {res.requirement}{part}, {res.check}. {res.message}"
        if res.evidence:
            example = short(res.evidence[0], 120)
            line += " For example: " + (example[:-1] if example.startswith("…") and example.endswith("'") else example)
        if res.finding:
            line += f" (finding `{res.finding}`)"
        out.append(line)
    return out


def contents_part(r: Reader) -> list[str]:
    rows = r.rows("SELECT table_name, data_type, last_change FROM gpkg_contents ORDER BY rowid")
    return [f"`gpkg_contents`: " + "; ".join(f"{code(t)} ({d}, {str(c).replace('T', ' ')})" for t, d, c in rows) + "."]


def styles_part(r: Reader) -> tuple[list[str], dict]:
    styles = r.rows("SELECT id, style, uri FROM gpkgext_styles ORDER BY id")
    names = {i: s for i, s, _ in styles}
    ends = all((u or "").endswith(f"/{s}.json") for _, s, u in styles)
    out = [f"`gpkgext_styles`: {len(styles)} styles, " + ", ".join(code(s) for _, s, _ in styles) + ". "
           + ("Each `uri` is a path on the producing machine that ends in the style's name and `.json`, such as "
              f"{code(short(styles[0][2]))}." if ends and styles else "")]
    return out, names


def stylesheets_part(r: Reader, names: dict) -> tuple[list[str], dict]:
    facts = {"sources": defaultdict(set), "geodataclass": 0, "source_layers": defaultdict(set)}
    out = ["`gpkgext_stylesheets`: one per style, each a Mapbox GL style sheet:", ""]
    for sid, style_id, fmt, blob in r.rows("SELECT id, style_id, format, stylesheet FROM gpkgext_stylesheets ORDER BY id"):
        try:
            style = json.loads(unwrap(blob))
        except (ValueError, OSError):
            out.append(f"- row {sid}: {fmt}, {len(blob)} bytes that aren't JSON.")
            continue
        sources = []
        for name, src in (style.get("sources") or {}).items():
            facts["sources"][name].add(src.get("url", ""))
            facts["geodataclass"] += "geoDataClass" in src
            sources.append(f"{code(name)} ({src.get('type')}, `url` {code(short(src.get('url', '(none)'), 32))})")
        for layer in style.get("layers") or []:
            if layer.get("source-layer"):
                facts["source_layers"][layer.get("source")].add(layer["source-layer"])
        gzipped = ", gzipped" if blob[:2] == b"\x1f\x8b" else ""
        out.append(f"- row {sid} ({names.get(style_id, style_id)}): {fmt}, {len(blob)} bytes{gzipped}, "
                   f"{len(style.get('layers') or [])} layers; sources {', '.join(sources)}; "
                   f"`sprite` {code(short(style.get('sprite', '(none)'), 40))}.")
    return out, facts


def symbols_part(r: Reader) -> tuple[list[str], dict]:
    contents = r.rows("SELECT id, format, content, uri FROM gpkgext_symbol_content ORDER BY id")
    sizes, digests = {}, {}
    out = ["`gpkgext_symbol_content`:", ""]
    for cid, fmt, blob, uri in contents:
        size = png_size(blob)
        sizes[cid] = size
        digests[cid] = hashlib.sha256(blob).hexdigest()
        out.append(f"- row {cid}: {fmt}, {len(blob)} bytes, "
                   + (f"{size[0]} × {size[1]} pixels" if size else "not a PNG")
                   + f"; `uri` {code(short(uri or '', 40))}.")
    distinct = len(set(digests.values()))
    out += ["", f"{len(contents)} sheets, {distinct} different images (by SHA-256).", ""]

    symbols = r.rows("SELECT id, symbol, uri FROM gpkgext_symbols")
    names = Counter(s for _, s, _ in symbols)
    same = sum(u == s for _, s, u in symbols)
    images = r.rows("SELECT symbol_id, content_id, width, height, offset_x, offset_y, pixel_ratio "
                    "FROM gpkgext_symbol_images")
    per_symbol = Counter(i[0] for i in images)
    per_sheet = Counter(i[1] for i in images)
    off = [i for i in images if sizes.get(i[1]) and None not in i[2:6]
           and (i[4] + i[2] > sizes[i[1]][0] or i[5] + i[3] > sizes[i[1]][1])]
    ratios = sorted({i[6] for i in images}, key=str)
    out.append(f"`gpkgext_symbols`: {len(symbols)} rows for {len(names)} names; `uri` equals `symbol` in "
               f"{same} of them.")
    out += ["", f"`gpkgext_symbol_images`: {len(images)} rows; "
               + ("one per symbol" if set(per_symbol.values()) == {1} and len(per_symbol) == len(symbols)
                  else f"{len(per_symbol)} symbols have images")
               + "; per sheet " + ", ".join(f"{c}: {n}" for c, n in sorted(per_sheet.items()))
               + f"; `pixel_ratio` {', '.join(str(x) for x in ratios)}; "
               + ("every rectangle lies on its sheet." if not off else f"{len(off)} rectangles go past their sheet.")]
    return out, {"sizes": sizes, "off": off}


def fonts_part(r: Reader) -> tuple[list[str], dict]:
    out = ["`gpkgext_fonts`:", ""]
    facts = {"fonts": {}, "glyph_names": []}
    for fid, name, font, glyphs in r.rows("SELECT id, name, font, glyphs FROM gpkgext_fonts ORDER BY id"):
        what_font = "NULL" if font is None else f"{len(font)} bytes, {describe_font_blob(font)}"
        if font is not None:
            facts["fonts"][name] = describe_font_blob(font)
        if glyphs is None:
            what_glyphs = "NULL"
        else:
            names = zip_names(glyphs)
            if names is None:
                what_glyphs = f"{len(glyphs)} bytes, not a zip"
            else:
                facts["glyph_names"] += names
                folders = sorted({n.rsplit("/", 1)[0] for n in names if "/" in n})
                what_glyphs = (f"{len(glyphs)} bytes, a zip of {len(names)} files"
                               + (f" in {listed([code(f) for f in folders], 2)}" if folders else " at its top level")
                               + f", such as {code(names[0].rsplit('/', 1)[-1])}")
        out.append(f"- row {fid} ({code(name)}): `font` {what_font}; `glyphs` {what_glyphs}.")
    return out, facts


def annotations_part(r: Reader, names: dict) -> list[str]:
    sa = r.rows("SELECT id, type, title, uri FROM gpkgext_semantic_annotations ORDER BY id")
    titles = {i: t for i, _, t, _ in sa}
    refs = r.rows("SELECT table_name, key_value, sa_id FROM gpkgext_sa_reference")
    by_table = Counter(t for t, _, _ in refs)
    per_style = defaultdict(list)
    for t, key, sa_id in refs:
        if t == "gpkgext_styles":
            per_style[key].append(titles.get(sa_id, str(sa_id)))
    return [
        "`gpkgext_semantic_annotations`: " + "; ".join(f"{i}: {ty} {code(t)}, {code(u)}" for i, ty, t, u in sa) + ".",
        "",
        "`gpkgext_sa_reference`: " + ", ".join(f"{n} {'row' if n == 1 else 'rows'} for {code(t)}" for t, n in by_table.most_common())
        + ". The styles' GeoDataClasses: "
        + "; ".join(f"{names.get(k, k)}: {', '.join(sorted(v))}" for k, v in sorted(per_style.items())) + ".",
    ]


def registration_part(r: Reader, sheets: dict) -> list[str]:
    out = []
    if "gpkg_extensions" in r.tables:
        ext = r.rows("SELECT extension_name, definition, count(*) FROM gpkg_extensions GROUP BY 1, 2")
        out += ["`gpkg_extensions`: " + "; ".join(f"{n} rows {code(e)} ({code(d)})" for e, d, n in ext) + ".", ""]
    if "gpkgext_vt_layers" in r.tables:
        layers = r.rows("SELECT table_name, name FROM gpkgext_vt_layers "
                        "WHERE table_name IS NOT NULL AND name IS NOT NULL")
        per_table = Counter(t for t, _ in layers)
        present = {(t.lower(), n) for t, n in layers}
        missing = sorted(f"{code(layer)} ({src})" for src, used in sheets["source_layers"].items()
                         for layer in used if (str(src).lower(), layer) not in present)
        out.append("`gpkgext_vt_layers`: "
                   + (", ".join(f"{n} layers of {code(t)}" for t, n in sorted(per_table.items()))
                      or "no rows with a table and a name")
                   + ". " +(f"Source layers that the style sheets use but that aren't among them: {', '.join(missing)}."
                             if missing else "Every source layer the style sheets use is among them."))
    return out


def answers_part(meta: dict, r: Reader, sheets: dict, symbols: dict, fonts: dict) -> list[str]:
    """What the GeoPackage answers of the example's questions, by question id."""
    numbers = {q["id"]: n for n, q in enumerate(meta.get("question", []), start=1)}
    portrayal = ["gpkgext_styles", "gpkgext_stylesheets", "gpkgext_symbols", "gpkgext_symbol_images",
                 "gpkgext_symbol_content", "gpkgext_fonts", "gpkgext_semantic_annotations", "gpkgext_sa_reference",
                 "gpkg_extensions"]
    urls = sorted({u for us in sheets["sources"].values() for u in us})
    sizes = [f"{w} × {h}" for w, h in sorted({s for s in symbols["sizes"].values() if s})]
    names = fonts["glyph_names"]
    answers = {
        "tables": ("Yes: it has all of them." if all(t in r.tables for t in portrayal) else
                   "Not all: it lacks " + ", ".join(code(t) for t in portrayal if t not in r.tables) + "."),
        "stored-style-sheets": ("As the tile server served them: each source's `url` is a TileJSON on the tile "
                                f"server, such as {code(urls[0])}, and "
                                + ("no source has a `geoDataClass`." if not sheets["geodataclass"]
                                   else f"{sheets['geodataclass']} sources have a `geoDataClass`.")) if urls else "",
        "sprite-sizes": (f"{', '.join(sizes)} pixels; "
                         + ("every rectangle in `gpkgext_symbol_images` lies on its sheet." if not symbols["off"]
                            else f"{len(symbols['off'])} rectangles go past their sheet.")),
        "font-encoding": "; ".join(f"{code(n)}: {d}" for n, d in fonts["fonts"].items()) + ".",
        "glyph-names": (f"{len(names)} files, all named {{rangeLo-rangeHi}}.pbf"
                        if names and all(n.rsplit("/", 1)[-1].endswith(".pbf") and "-" in n for n in names) else "")
                       + (", inside folders." if any("/" in n for n in names) else ", at the top level of each zip."),
    }
    return [f"- Question {numbers[q]}: {a}"
            for q, a in answers.items() if q in numbers and a]


def blocks(*parts: list[str]) -> list[str]:
    """The parts, each a paragraph or a paragraph and a list, with a blank line between them."""
    out: list[str] = []
    for part in parts:
        if part:
            out += ([""] if out else []) + part
    return out


def section(entry: dict, meta: dict, gpkg: Path, snapshot: dict) -> str:
    results = validate(gpkg, snapshot)
    r = Reader(gpkg)
    try:
        styles, names = styles_part(r)
        sheet_lines, sheets = stylesheets_part(r, names)
        symbol_lines, symbols = symbols_part(r)
        font_lines, fonts = fonts_part(r)
        out = [
            entry["intro"],
            "",
            (f"Written by `uv run python -m gpkg_portrayal.describe` from `{entry['gpkg']}` "
             f"({gpkg.stat().st_size} bytes). Don't edit it by hand."),
            "",
            matching_sizes(r, meta),
            "",
            *results_part(results, snapshot),
            "",
            "**The portrayal tables.** Rows, and what each BLOB holds:",
            "",
            *blocks(contents_part(r), styles, sheet_lines, symbol_lines, font_lines,
                    annotations_part(r, names), registration_part(r, sheets)),
            "",
            "**What it answers of the questions for Compusult above:**",
            "",
            *answers_part(meta, r, sheets, symbols, fonts),
        ]
    finally:
        r.close()
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("example", nargs="?", default="24-010-compusult", help="a folder under examples/")
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if a file would change")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    folder = EXAMPLES / args.example
    meta = load_example(folder)
    snapshot = load_snapshot()
    changed = 0
    for entry in meta.get("described", []):
        gpkg = ROOT / entry["gpkg"]
        path = folder / entry["out"]
        if not gpkg.is_file():
            print(f"skipped: {gpkg} isn't on this machine; {path.name} stays as it is")
            continue
        text = section(entry, meta, gpkg, snapshot)
        if path.is_file() and path.read_text(encoding="utf-8").replace("\r\n", "\n") == text:
            print(f"unchanged: {path}")
            continue
        changed += 1
        if args.check:
            print(f"would change: {path}")
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote: {path}")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
