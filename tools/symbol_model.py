"""Try the symbol model proposed on opengeospatial/geopackage#697 on RBT_Europe.gpkg.

The proposal (2026-12-03, not a decision of the SWG):

1. `gpkgext_symbols.uri` is UNIQUE, so the file's per-style copies of a symbol become one row.
2. Symbols are linked to the styles that use them through 24-049 semantic annotations:
   one annotation of type `Style` per style, referenced by the style's row through its
   integer key (a `gpkgext_sa_reference` row for `gpkgext_styles`, `id`; Jerome, #697,
   2026-12-04) and by one `gpkgext_sa_reference` row (table `gpkgext_symbols`) per symbol
   it uses. The annotation's own `uri` stays empty. The styles' `uri`s are set to NULL in
   the model, to show the link doesn't need them.
3. Lookup: a style's symbol name resolves first among the symbols linked to that style,
   then among the symbols linked to no style. A name is unique within each of those sets.
4. For Mapbox GL, a style's `sprite` equals the `uri` of the `gpkgext_symbol_content` row
   that holds its sheet. An identical sheet is stored once, so `sprite` is rewritten.

Two variants are built in work/:
  A  every symbol linked to every style whose sheet has it (as the file implies);
  B  symbols on every sheet left unlinked (shared), only the others linked.

Then every symbol name the five style sheets can ask for (`icon-image`, `*-pattern`,
literal or as an output of `match`/`step`/`case`/`coalesce`) is looked up, both through
the symbols (rule 3) and through the sprite sheet (rule 4), and in the original file.

Reads the source read-only. Usage: uv run tools/symbol_model.py [data/RBT_Europe.gpkg]
"""

import hashlib
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "RBT_Europe.gpkg"
WORK = ROOT / "work"

IMAGE_PROPS = ("icon-image", "fill-pattern", "line-pattern", "background-pattern",
               "fill-extrusion-pattern")


# --- what names a style sheet can ask for -------------------------------------------

def outputs(v, data_driven):
    """Symbol names an image property value can produce. Appends to data_driven what
    can't be resolved without the data (get, concat, tokens)."""
    if isinstance(v, str):
        if "{" in v:
            data_driven.append(v)
            return []
        return [v]
    if isinstance(v, dict) and "stops" in v:  # legacy function
        return [n for _, out in v["stops"] for n in outputs(out, data_driven)]
    if not isinstance(v, list) or not v:
        return []
    op = v[0]
    if op == "literal":
        return outputs(v[1], data_driven)
    if op == "match":  # input, label, out, label, out, ..., fallback
        outs = v[3:-1:2] + [v[-1]]
    elif op == "step":  # input, out0, stop, out, ...
        outs = [v[2]] + v[4::2]
    elif op == "case":  # cond, out, ..., fallback
        outs = v[2:-1:2] + [v[-1]]
    elif op in ("coalesce", "image"):
        outs = v[1:]
    else:
        data_driven.append(json.dumps(v)[:80])
        return []
    return [n for o in outs for n in outputs(o, data_driven)]


def requested_names(sheet):
    names, data_driven, hidden = Counter(), [], set()
    for layer in sheet["layers"]:
        props = {**layer.get("layout", {}), **layer.get("paint", {})}
        for p in IMAGE_PROPS:
            if p in props:
                for n in outputs(props[p], data_driven):
                    if n:  # "" means no image
                        names[n] += 1
                        if layer.get("layout", {}).get("visibility") == "none":
                            hidden.add(n)
    return names, data_driven, hidden


# --- the model -----------------------------------------------------------------------

DDL = """
CREATE TABLE gpkgext_styles (id INTEGER PRIMARY KEY, style TEXT NOT NULL, description TEXT,
  uri TEXT, UNIQUE(uri));
CREATE TABLE gpkgext_stylesheets (id INTEGER PRIMARY KEY, style_id INTEGER NOT NULL,
  format TEXT NOT NULL, stylesheet BLOB NOT NULL, UNIQUE(style_id, format));
CREATE TABLE gpkgext_symbols (id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, title TEXT,
  description TEXT, uri TEXT NOT NULL, UNIQUE(uri));
CREATE TABLE gpkgext_symbol_content (id INTEGER PRIMARY KEY, format TEXT NOT NULL,
  content BLOB NOT NULL, uri TEXT NOT NULL, UNIQUE(uri));
CREATE TABLE gpkgext_symbol_images (id INTEGER PRIMARY KEY, symbol_id INTEGER NOT NULL,
  content_id INTEGER NOT NULL, width INTEGER, height INTEGER, offset_x INTEGER,
  offset_y INTEGER, pixel_ratio INTEGER);
CREATE TABLE gpkgext_semantic_annotations (id INTEGER PRIMARY KEY, type TEXT NOT NULL,
  title TEXT NOT NULL, description TEXT, uri TEXT);
CREATE TABLE gpkgext_sa_reference (table_name TEXT NOT NULL, key_column_name TEXT,
  key_value INTEGER, sa_id INTEGER NOT NULL);
"""


def build(src, variant):
    out = WORK / f"rbt-symbol-model-{variant}.gpkg"
    out.unlink(missing_ok=True)
    db = sqlite3.connect(out)
    db.executescript(DDL)

    styles = src.execute("SELECT id, style, description, uri FROM gpkgext_styles").fetchall()
    # uri left NULL: the Style link goes through the integer key only
    db.executemany("INSERT INTO gpkgext_styles VALUES (?,?,?,NULL)", [r[:3] for r in styles])

    # one content row per distinct sheet; its uri is the first style's sprite URL
    content_map, sheet_uri = {}, {}
    for cid, fmt, blob, uri in src.execute(
            "SELECT id, format, content, uri FROM gpkgext_symbol_content ORDER BY id"):
        h = hashlib.sha1(blob).hexdigest()
        if h not in sheet_uri:
            sheet_uri[h] = uri
            db.execute("INSERT INTO gpkgext_symbol_content VALUES (?,?,?,?)",
                       (len(sheet_uri), fmt, blob, uri))
        content_map[cid] = list(sheet_uri).index(h) + 1

    # one symbol per uri
    symbol_map, new_ids = {}, {}
    for sid, sym, title, desc, uri in src.execute(
            "SELECT id, symbol, title, description, uri FROM gpkgext_symbols ORDER BY id"):
        if uri not in new_ids:
            new_ids[uri] = len(new_ids) + 1
            db.execute("INSERT INTO gpkgext_symbols VALUES (?,?,?,?,?)",
                       (new_ids[uri], sym, title, desc, uri))
        symbol_map[sid] = new_ids[uri]

    # images, deduplicated on (symbol, content, rectangle)
    seen = set()
    for _, sid, cid, *rect in src.execute("SELECT * FROM gpkgext_symbol_images ORDER BY id"):
        key = (symbol_map[sid], content_map[cid], *rect)
        if key not in seen:
            seen.add(key)
            db.execute("INSERT INTO gpkgext_symbol_images (symbol_id, content_id, width, "
                       "height, offset_x, offset_y, pixel_ratio) VALUES (?,?,?,?,?,?,?)", key)

    # style sheets, with sprite rewritten to the stored sheet's uri
    old_content_uri = dict(src.execute("SELECT uri, id FROM gpkgext_symbol_content"))
    rewritten = 0
    for row in src.execute("SELECT id, style_id, format, stylesheet FROM gpkgext_stylesheets"):
        sheet = json.loads(row[3])
        new_cid = content_map[old_content_uri[sheet["sprite"]]]
        new_uri = list(sheet_uri.values())[new_cid - 1]
        if sheet["sprite"] != new_uri:
            sheet["sprite"] = new_uri
            rewritten += 1
        db.execute("INSERT INTO gpkgext_stylesheets VALUES (?,?,?,?)",
                   (*row[:3], json.dumps(sheet).encode()))

    # which symbols each style's sheet has, in the original file
    style_symbols = defaultdict(set)
    for row in src.execute("SELECT id, uri FROM gpkgext_styles"):
        sheet = json.loads(src.execute(
            "SELECT stylesheet FROM gpkgext_stylesheets WHERE style_id=?", (row[0],)).fetchone()[0])
        cid = old_content_uri[sheet["sprite"]]
        for (sid,) in src.execute(
                "SELECT symbol_id FROM gpkgext_symbol_images WHERE content_id=?", (cid,)):
            style_symbols[row[0]].add(symbol_map[sid])
    everywhere = set.intersection(*style_symbols.values())

    # the links: one Style annotation per style, referenced by the style's row (integer
    # key) and by each symbol it uses
    refs = 0
    for style_id, *_ in styles:
        cur = db.execute("INSERT INTO gpkgext_semantic_annotations (type, title) "
                         "VALUES ('Style', ?)", (f"style {style_id}",))
        sa_id = cur.lastrowid
        db.execute("INSERT INTO gpkgext_sa_reference VALUES ('gpkgext_styles','id',?,?)",
                   (style_id, sa_id))
        linked = style_symbols[style_id] - (everywhere if variant == "B" else set())
        for sym in sorted(linked):
            db.execute("INSERT INTO gpkgext_sa_reference VALUES ('gpkgext_symbols','id',?,?)",
                       (sym, sa_id))
            refs += 1
    db.commit()
    counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in (
        "gpkgext_symbols", "gpkgext_symbol_images", "gpkgext_symbol_content",
        "gpkgext_semantic_annotations", "gpkgext_sa_reference")}
    return db, counts, rewritten, len(everywhere)


# --- lookups -------------------------------------------------------------------------

def lookup_symbols_first(db, style_id, name):
    """Rule 3: linked to the style, then linked to no style."""
    linked = db.execute("""
        SELECT DISTINCT s.id FROM gpkgext_symbols s
        JOIN gpkgext_sa_reference r ON r.table_name='gpkgext_symbols' AND r.key_value=s.id
        JOIN gpkgext_semantic_annotations a ON a.id=r.sa_id AND a.type='Style'
        JOIN gpkgext_sa_reference rs ON rs.sa_id=a.id AND rs.table_name='gpkgext_styles'
          AND rs.key_column_name='id' AND rs.key_value=?
        WHERE s.symbol=?""", (style_id, name)).fetchall()
    if linked:
        return [i for (i,) in linked]
    return [i for (i,) in db.execute("""
        SELECT s.id FROM gpkgext_symbols s WHERE s.symbol=? AND NOT EXISTS (
          SELECT 1 FROM gpkgext_sa_reference r JOIN gpkgext_semantic_annotations a
          ON a.id=r.sa_id AND a.type='Style'
          WHERE r.table_name='gpkgext_symbols' AND r.key_value=s.id)""", (name,))]


def lookup_sprite(db, sheet, name):
    """Rule 4: sprite -> content row -> its images -> their symbols."""
    return [i for (i,) in db.execute("""
        SELECT DISTINCT s.id FROM gpkgext_symbol_content c
        JOIN gpkgext_symbol_images i ON i.content_id=c.id
        JOIN gpkgext_symbols s ON s.id=i.symbol_id
        WHERE c.uri=? AND s.symbol=?""", (sheet["sprite"], name))]


def uniqueness(db):
    """Names repeated among the symbols linked to one style, or among unlinked ones."""
    per_style = db.execute("""
        SELECT a.id, s.symbol, count(*) FROM gpkgext_symbols s
        JOIN gpkgext_sa_reference r ON r.table_name='gpkgext_symbols' AND r.key_value=s.id
        JOIN gpkgext_semantic_annotations a ON a.id=r.sa_id AND a.type='Style'
        GROUP BY a.id, s.symbol HAVING count(*) > 1""").fetchall()
    unlinked = db.execute("""
        SELECT symbol, count(*) FROM gpkgext_symbols s WHERE NOT EXISTS (
          SELECT 1 FROM gpkgext_sa_reference r WHERE r.table_name='gpkgext_symbols'
          AND r.key_value=s.id) GROUP BY symbol HAVING count(*) > 1""").fetchall()
    style_annotations = db.execute("""
        SELECT max(n) FROM (SELECT count(*) n FROM gpkgext_sa_reference r
          JOIN gpkgext_semantic_annotations a ON a.id=r.sa_id AND a.type='Style'
          WHERE r.table_name='gpkgext_styles' GROUP BY r.key_value)""").fetchone()[0]
    return len(per_style), len(unlinked), style_annotations


def main():
    src = sqlite3.connect(f"file:{SRC.as_posix()}?mode=ro&immutable=1", uri=True)
    WORK.mkdir(exist_ok=True)
    styles = src.execute("SELECT id, style FROM gpkgext_styles ORDER BY id").fetchall()
    sheets = {sid: json.loads(b) for sid, b in src.execute(
        "SELECT style_id, stylesheet FROM gpkgext_stylesheets")}

    print("# Symbol model on RBT_Europe.gpkg\n")
    print("## What the style sheets ask for\n")
    print("| style | names asked for | in hidden layers | data-driven values |")
    print("|---|---|---|---|")
    asked = {}
    for sid, name in styles:
        names, dd, hidden = requested_names(sheets[sid])
        asked[sid] = (names, hidden)
        print(f"| {sid} {name} | {len(names)} | {len(hidden)} | {len(dd)} |")
        for v in dd:
            print(f"|  | | | `{v}` |")

    print("\n## Original file, through the sprite sheet\n")
    for sid, name in styles:
        names, hidden = asked[sid]
        res = {n: lookup_sprite(src, sheets[sid], n) for n in names}
        missing = sorted(n for n, r in res.items() if not r)
        multi = sorted(n for n, r in res.items() if len(r) > 1)
        print(f"- {sid} {name}: {sum(len(r) == 1 for r in res.values())} of {len(names)} "
              f"resolve to one symbol; none: {missing or '-'}"
              f"{' (hidden: ' + str(sorted(set(missing) & hidden)) + ')' if set(missing) & hidden else ''}"
              f"; several: {multi or '-'}")

    for variant in ("A", "B"):
        db, counts, rewritten, shared = build(src, variant)
        mdl = {sid: json.loads(b) for sid, b in db.execute(
            "SELECT style_id, stylesheet FROM gpkgext_stylesheets")}
        print(f"\n## Variant {variant}\n")
        print(f"Rows: {counts}. `sprite` rewritten in {rewritten} style sheets. "
              f"Symbols on every sheet: {shared}"
              f"{' (left unlinked)' if variant == 'B' else ''}.")
        dup_style, dup_unlinked, per_style = uniqueness(db)
        print(f"Names repeated among one style's linked symbols: {dup_style}; "
              f"among unlinked symbols: {dup_unlinked}. "
              f"Most `Style` annotations on one style: {per_style}.\n")
        for sid, name in styles:
            names, hidden = asked[sid]
            a = {n: lookup_symbols_first(db, sid, n) for n in names}
            b = {n: lookup_sprite(db, mdl[sid], n) for n in names}
            one = sum(len(r) == 1 for r in a.values())
            none = sorted(n for n, r in a.items() if not r)
            several = sorted(n for n, r in a.items() if len(r) > 1)
            disagree = sorted(n for n in names if sorted(a[n]) != sorted(b[n]))
            print(f"- {sid} {name}: {one} of {len(names)} resolve to one symbol "
                  f"(symbols first); none: {none or '-'}; several: {several or '-'}; "
                  f"symbols-first and sprite disagree: {disagree or '-'}")
        db.close()


if __name__ == "__main__":
    main()
