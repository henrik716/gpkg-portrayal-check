"""Build small GeoPackages for the validator and its test cases.

Usage:
  uv run python -m gpkg_portrayal.build [--out work/base.gpkg]
  uv run python -m gpkg_portrayal.build --case cases/fonts/neither-font-nor-glyphs.sql [--out work/case.gpkg]
  uv run python -m gpkg_portrayal.build --example 24-010-compusult [--out work/example.gpkg]

The base GeoPackage is a GeoPackage 1.4 with one feature table (`places`, two points). Its core tables use
the DDL of the GeoPackage 1.4 specification (Annex C). The portrayal tables (24-050) and the semantic
annotation tables (24-049) are created with the documents' own example SQL, taken from the snapshot, and hold
one style: a Mapbox GL style sheet whose source `url` is a GeoDataClass that annotates `places`, two symbols
(an SVG, and a PNG sprite sheet with both; `marker` is tied to the style by an annotation of the `Style` type,
`square` is shared), and one font. The font is a stub: it has the TrueType signature and
nothing else. The extension tables are registered in `gpkg_extensions` under provisional names, because
24-050 and 24-049 don't name their extensions.

A case is SQL applied to the base. Its header says what it breaks and what the validator should report:

  -- breaks: each font row needs `font` or `glyphs` (part 2 of /fonts)
  -- expect: differs /req/geopackage-styling/fonts part 2

An example (examples/<name>/examples.sql) is SQL applied to the core and the empty extension tables, without
the base content and without the provisional registrations: it brings its own.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import struct
import sys
import zipfile
import zlib
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from gpkg_portrayal.spec_model import load_snapshot

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "cases"
EXAMPLES = ROOT / "examples"
APPLICATION_ID = 0x47504B47  # "GPKG"
USER_VERSION = 10400  # GeoPackage 1.4.0

# GeoPackage 1.4, Annex C (spec/core/annexes/ddl.adoc in opengeospatial/geopackage)
CORE_DDL = """
CREATE TABLE gpkg_spatial_ref_sys (
  srs_name TEXT NOT NULL,
  srs_id INTEGER PRIMARY KEY,
  organization TEXT NOT NULL,
  organization_coordsys_id INTEGER NOT NULL,
  definition  TEXT NOT NULL,
  description TEXT
);
CREATE TABLE gpkg_contents (
  table_name TEXT NOT NULL PRIMARY KEY,
  data_type TEXT NOT NULL,
  identifier TEXT UNIQUE,
  description TEXT DEFAULT '',
  last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  min_x DOUBLE,
  min_y DOUBLE,
  max_x DOUBLE,
  max_y DOUBLE,
  srs_id INTEGER,
  CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
);
CREATE TABLE gpkg_geometry_columns (
  table_name TEXT NOT NULL,
  column_name TEXT NOT NULL,
  geometry_type_name TEXT NOT NULL,
  srs_id INTEGER NOT NULL,
  z TINYINT NOT NULL,
  m TINYINT NOT NULL,
  CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
  CONSTRAINT uk_gc_table_name UNIQUE (table_name),
  CONSTRAINT fk_gc_tn FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name),
  CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys (srs_id)
);
CREATE TABLE gpkg_extensions (
  table_name TEXT,
  column_name TEXT,
  extension_name TEXT NOT NULL,
  definition TEXT NOT NULL,
  scope TEXT NOT NULL,
  CONSTRAINT ge_tce UNIQUE (table_name, column_name, extension_name)
);
"""
WGS84 = ('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,AUTHORITY["EPSG","7030"]],'
         'AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],'
         'UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AXIS["Latitude",NORTH],'
         'AXIS["Longitude",EAST],AUTHORITY["EPSG","4326"]]')
PLACES = [("point 1", 9.80, 61.90), ("point 2", 9.85, 61.95)]

# Names and URIs of the example style; example.org is reserved for examples.
GEODATACLASS = "https://example.org/geodataclass/places"
STYLE_URI = f"gpkgstyle::{GEODATACLASS}::example::default"
STYLE_ANNOTATION_URI = "https://example.org/style/default"
SPRITE_URI = "sprites/default"
EXTENSION_NAMES = {"styling": "draft_portrayal", "semantic-annotations": "draft_semantic_annotations"}
SVG_MARKER = (b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">'
              b'<circle cx="4" cy="4" r="3" fill="#c0392b"/></svg>')


def gpkg_point(x: float, y: float, srs_id: int = 4326) -> bytes:
    """A point as a GeoPackage geometry blob: header without envelope, little-endian, then WKB."""
    header = b"GP" + bytes([0, 0b00000001]) + struct.pack("<i", srs_id)
    return header + struct.pack("<BIdd", 1, 1, x, y)


def png(width: int, height: int, pixel) -> bytes:
    """A minimal RGBA PNG; `pixel(x, y)` gives an (r, g, b, a) tuple."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def sprite_sheet() -> bytes:
    """16 x 8 pixels: the marker (red) on the left, the square (blue) on the right."""
    return png(16, 8, lambda x, y: (192, 57, 43, 255) if x < 8 else (41, 128, 185, 255))


def glyphs_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("0-255.pbf", b"")
    return buffer.getvalue()


def mapbox_style() -> bytes:
    style = {
        "version": 8,
        "name": "default",
        "sources": {"places": {"type": "vector", "url": GEODATACLASS}},
        "sprite": SPRITE_URI,
        "glyphs": "{fontstack}/{range}.pbf",
        "layers": [{
            "id": "places", "type": "symbol", "source": "places", "source-layer": "places",
            "layout": {"icon-image": "marker", "text-field": ["get", "name"], "text-font": ["Demo Sans"]},
        }],
    }
    return json.dumps(style, indent=1).encode("utf-8")


def insert(conn: sqlite3.Connection, table: str, row: dict) -> int:
    """Insert the values of `row` whose columns the table has (the example SQL decides which it has)."""
    columns = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
    row = {k: v for k, v in row.items() if k in columns}
    names = ", ".join(f'"{k}"' for k in row)
    cursor = conn.execute(f'INSERT INTO "{table}" ({names}) VALUES ({", ".join("?" * len(row))})', list(row.values()))
    return cursor.lastrowid or 0


def example_sql(snapshot: dict) -> dict[str, list[str]]:
    """The example SQL that runs, per document, in the order of the documents."""
    out: dict[str, list[str]] = {name: [] for name in snapshot["documents"]}
    for req in snapshot["requirements"].values():
        for example in req["examples"]:
            if example["runs"] and not example.get("in_context"):  # queries only run once every table is there
                out[req["document"]].append(example["sql"])
    return out


def create_core(conn: sqlite3.Connection) -> None:
    """The GeoPackage 1.4 core: header, the core tables, and the three SRS rows every GeoPackage has."""
    conn.execute(f"PRAGMA application_id = {APPLICATION_ID}")
    conn.execute(f"PRAGMA user_version = {USER_VERSION}")
    conn.executescript(CORE_DDL)
    srs = [("WGS 84 geodetic", 4326, "EPSG", 4326, WGS84, "longitude/latitude coordinates in decimal degrees"),
           ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", "undefined cartesian coordinate reference system"),
           ("Undefined geographic SRS", 0, "NONE", 0, "undefined", "undefined geographic coordinate reference system")]
    conn.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?, ?, ?, ?, ?, ?)", srs)


def create_extension_tables(conn: sqlite3.Connection, snapshot: dict, register: bool = True) -> None:
    """The 24-050 and 24-049 tables, created with the documents' example SQL, and registered under provisional
    names unless `register` is false."""
    before = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    for document, statements in example_sql(snapshot).items():
        for sql in statements:
            conn.executescript(sql)
        after = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if register:
            for table in sorted(after - before - {"sqlite_sequence"}):
                conn.execute("INSERT INTO gpkg_extensions VALUES (?, NULL, ?, ?, 'read-write')",
                             (table, EXTENSION_NAMES.get(document, f"draft_{document.replace('-', '_')}"),
                              snapshot["documents"][document]["external_id"]))
        before = after


def build_base(path: Path, snapshot: dict | None = None) -> Path:
    snapshot = snapshot or load_snapshot()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        create_core(conn)
        conn.execute("CREATE TABLE places (fid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, geom POINT, name TEXT)")
        for name, x, y in PLACES:
            conn.execute("INSERT INTO places (geom, name) VALUES (?, ?)", (gpkg_point(x, y), name))
        xs, ys = [p[1] for p in PLACES], [p[2] for p in PLACES]
        conn.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier, min_x, min_y, max_x, max_y, srs_id)"
                     " VALUES ('places', 'features', 'places', ?, ?, ?, ?, 4326)", (min(xs), min(ys), max(xs), max(ys)))
        conn.execute("INSERT INTO gpkg_geometry_columns VALUES ('places', 'geom', 'POINT', 4326, 0, 0)")
        create_extension_tables(conn, snapshot)

        style = insert(conn, "gpkgext_styles", {"id": 1, "style": "default", "description": "An example style",
                                                "uri": STYLE_URI})
        insert(conn, "gpkgext_stylesheets", {"id": 1, "style_id": style, "format": "mbstyle",
                                             "stylesheet": mapbox_style()})
        symbols = {}
        for i, (symbol, title) in enumerate([("marker", "Marker"), ("square", "Square")], start=1):
            symbols[symbol] = insert(conn, "gpkgext_symbols", {
                "id": i, "symbol": symbol, "title": title, "description": f"The {symbol} symbol",
                "uri": f"gpkgsym::{GEODATACLASS}::example::default::{symbol}"})
        svg = insert(conn, "gpkgext_symbol_content", {"id": 1, "format": "image/svg+xml", "content": SVG_MARKER,
                                                      "uri": "symbols/marker.svg"})
        sheet = insert(conn, "gpkgext_symbol_content", {"id": 2, "format": "image/png", "content": sprite_sheet(),
                                                        "uri": SPRITE_URI})
        insert(conn, "gpkgext_symbol_images", {"id": 1, "symbol_id": symbols["marker"], "content_id": svg})
        for i, (symbol, offset_x) in enumerate([("marker", 0), ("square", 8)], start=2):
            insert(conn, "gpkgext_symbol_images", {
                "id": i, "symbol_id": symbols[symbol], "content_id": sheet, "width": 8, "height": 8,
                "offset_x": offset_x, "offset_y": 0, "pixel_ratio": 1})
        insert(conn, "gpkgext_fonts", {"id": 1, "name": "Demo Sans", "font": b"\x00\x01\x00\x00" + bytes(12),
                                       "glyphs": glyphs_zip()})

        annotation = insert(conn, "gpkgext_semantic_annotations", {
            "id": 1, "type": "GeoDataClass", "title": "Places", "description": "The example places",
            "uri": GEODATACLASS})
        places_rowid = conn.execute("SELECT rowid FROM gpkg_contents WHERE table_name = 'places'").fetchone()[0]
        insert(conn, "gpkgext_sa_reference", {"table_name": "gpkg_contents", "key_column_name": "rowid",
                                              "key_value": places_rowid, "sa_id": annotation})
        insert(conn, "gpkgext_sa_reference", {"table_name": "gpkgext_styles", "key_column_name": "id",
                                              "key_value": style, "sa_id": annotation})
        # The style's own annotation of the `Style` type: it ties the style to the symbol only it uses (`marker`);
        # `square` has no such annotation and is available to every style (/symbol-styles).
        style_annotation = insert(conn, "gpkgext_semantic_annotations", {
            "id": 2, "type": "Style", "title": "Default style", "description": "The style and its own symbols",
            "uri": STYLE_ANNOTATION_URI})
        for table, key in (("gpkgext_styles", style), ("gpkgext_symbols", symbols["marker"])):
            insert(conn, "gpkgext_sa_reference", {"table_name": table, "key_column_name": "id", "key_value": key,
                                                  "sa_id": style_annotation})
        conn.commit()
    return path


@dataclass
class Expectation:
    outcome: str
    requirement: str
    part: int | None


@dataclass
class Case:
    path: Path
    breaks: str
    expect: list[Expectation]
    sql: str


# "-- expect: <outcome> <requirement> [part N] [(comment)]"
EXPECT = re.compile(r"^--\s*expect:\s*(\S+)\s+(.+?)(?:\s+part\s+(\d+))?(?:\s+\(.*\))?\s*$")


def read_case(path: Path) -> Case:
    text = path.read_text(encoding="utf-8")
    breaks, expect = "", []
    for line in text.splitlines():
        if line.startswith("-- breaks:"):
            breaks = line.split(":", 1)[1].strip()
        elif m := EXPECT.match(line):
            expect.append(Expectation(m[1], m[2], int(m[3]) if m[3] else None))
    return Case(path, breaks, expect, text)


def build_case(case: Path | Case, path: Path, snapshot: dict | None = None) -> Path:
    case = case if isinstance(case, Case) else read_case(case)
    build_base(path, snapshot)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(case.sql)
        conn.commit()
    return path


def example_path(example: str | Path) -> Path:
    """examples/<name>/examples.sql for a name, else the path given (a folder or the SQL file)."""
    path = Path(example)
    if not path.exists() and (EXAMPLES / str(example)).is_dir():
        path = EXAMPLES / str(example)
    return path / "examples.sql" if path.is_dir() else path


def build_example(example: str | Path, path: Path, snapshot: dict | None = None) -> Path:
    snapshot = snapshot or load_snapshot()
    sql = example_path(example).read_text(encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        create_core(conn)
        create_extension_tables(conn, snapshot, register=False)
        conn.executescript(sql)
        conn.commit()
    return path


def all_cases() -> list[Path]:
    return sorted(CASES.glob("*/*.sql"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--case", type=Path, help="SQL to apply to the base GeoPackage")
    parser.add_argument("--example", help="an example: a name under examples/, or its folder")
    parser.add_argument("--out", type=Path,
                        help="where to write it (default: work/base.gpkg, work/<case>.gpkg or work/<example>.gpkg)")
    args = parser.parse_args(argv)
    if args.case and args.example:
        parser.error("give --case or --example, not both")
    if args.example:
        sql = example_path(args.example)
        out = build_example(sql, args.out or ROOT / "work" / f"{sql.parent.name}.gpkg")
    elif args.case:
        out = args.out or ROOT / "work" / f"{args.case.parent.name}-{args.case.stem}.gpkg"
        build_case(args.case, out)
    else:
        out = build_base(args.out or ROOT / "work" / "base.gpkg")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
