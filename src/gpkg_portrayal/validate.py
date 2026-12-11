"""Check a GeoPackage against 24-050 and 24-049, requirement by requirement, and against GeoPackage 1.4 with
GDAL's validate_gpkg.py.

Usage: uv run python -m gpkg_portrayal.validate my.gpkg [--json out.json] [--resolve] [--strict]

Each result names a requirement (and the part, where there is one), a check, and an outcome:

  holds           the GeoPackage does what the text says
  differs         it does something else
  unspecified     it does something the text doesn't settle; the result names the finding on the text, if any
  not-applicable  the requirement doesn't apply (no `gpkgext_fonts` table: /fonts begins "If included")
  not-checked     the check wasn't run (whether URIs resolve, without --resolve)

The requirement text is what is checked (spec_model.text_tables). Where only the example SQL decides something,
such as whether a column may be NULL, the outcome is "unspecified". This checks a GeoPackage against a draft;
it is not a conformance test.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import sqlite3
import sys
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from xml.etree import ElementTree

from gpkg_portrayal.findings import JSON_OUT as FINDINGS_JSON
from gpkg_portrayal.findings import automatic_findings
from gpkg_portrayal.spec_model import TextTable, load_snapshot, text_tables

OUTCOMES = ("holds", "differs", "unspecified", "not-applicable", "not-checked")
CORE = "GeoPackage 1.4"
STYLES = "/req/geopackage-styling/styles"
STYLE_SHEETS = "/req/geopackage-styling/style-sheets"
SYMBOL_IMAGES = "/req/geopackage-styling/symbol-images"
SYMBOL_CONTENT = "/req/geopackage-styling/symbol-content"
FONTS = "/req/geopackage-styling/fonts"
MAPBOXGL = "/req/geopackage-styling/mapboxgl-style"
SYMBOL_STYLES = "/req/geopackage-styling/symbol-styles"
GEODATACLASS_SOURCES = ("vector", "raster", "raster-dem")  # the sources that may set a `geoDataClass` property
SA_REFERENCE = "/req/geopackage-semantic/sa-reference"
URI_RECOMMENDATIONS = {"gpkgext_styles": "/rec/geopackage-styling/styles-uris",
                       "gpkgext_symbols": "/rec/geopackage-styling/symbol-uris"}
NAMED_FORMATS = ("mbstyle", "sld")  # the text's examples of `format` values
MAPBOXGL_FORMATS = {"mbstyle"}  # taken to be Mapbox GL; the text doesn't say which value they use
URI = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:\S+$")
MEDIA_TYPE = re.compile(r"^[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+$")
GLYPH_RANGE = re.compile(r"^\d+-\d+\.pbf$")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FONT_SIGNATURES = {b"\x00\x01\x00\x00": "TrueType", b"true": "TrueType", b"OTTO": "OpenType"}
ROWID = {"rowid", "oid", "_rowid_"}
MAX_EVIDENCE = 10


@dataclass
class Result:
    requirement: str
    part: int | None
    check: str
    outcome: str
    message: str
    evidence: list[str] = field(default_factory=list)
    finding: str | None = None


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def as_bytes(value) -> bytes | None:
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8")
    return None


def describe_font_blob(data: bytes, depth: int = 0) -> str:
    """Name what a font BLOB holds, looking one layer into gzip and zip, so that a result says more than its
    first bytes: "TrueType, gzipped", "a zip of 2 files (….ttf)", "an HTML page titled …"."""
    if data[:4] in FONT_SIGNATURES:
        return FONT_SIGNATURES[data[:4]]
    if data[:4] == b"ttcf":
        return "a font collection (`ttcf`)"
    if data[:4] in (b"wOFF", b"wOF2"):
        return "WOFF" if data[:4] == b"wOFF" else "WOFF2"
    if data[:2] == b"\x1f\x8b" and depth == 0:
        try:
            return describe_font_blob(gzip.decompress(data), depth + 1) + ", gzipped"
        except (OSError, EOFError):
            return "a gzip stream that doesn't decompress"
    if data[:4] == b"PK\x03\x04" and depth == 0:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = [n for n in z.namelist() if not n.endswith("/")]
        except zipfile.BadZipFile:
            return "a broken zip file"
        return f"a zip of {len(names)} files ({', '.join(names[:3])}{', …' if len(names) > 3 else ''})"
    head = data[:2048].lstrip().lower()
    if head.startswith((b"<!doctype html", b"<html")):
        title = re.search(rb"<title>(.*?)</title>", data[:65536], re.S | re.I)
        return ("an HTML page" + (f" titled “{' '.join(title.group(1).decode('utf-8', 'replace').split())}”"
                                   if title else ""))
    return f"something that starts with {data[:4]!r}"


def png_size(data: bytes) -> tuple[int, int] | None:
    if data.startswith(PNG_SIGNATURE) and data[12:16] == b"IHDR":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    return None


def content_matches(media_type: str, data: bytes) -> bool | None:
    """Whether the bytes are of the media type; None for media types this doesn't know."""
    media_type = media_type.lower()
    if media_type == "image/png":
        return data.startswith(PNG_SIGNATURE)
    if media_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if media_type == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if media_type == "image/svg+xml":
        try:
            return ElementTree.fromstring(data).tag.rsplit("}", 1)[-1] == "svg"
        except ElementTree.ParseError:
            return False
    return None


def mapbox_problem(data: bytes) -> tuple[dict | None, str | None]:
    """The style, or why the bytes aren't a Mapbox GL style (JSON with version 8, sources and layers)."""
    try:
        style = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return None, f"not JSON ({e})"
    if not isinstance(style, dict):
        return None, "not a JSON object"
    lacking = [k for k, kind in (("sources", dict), ("layers", list)) if not isinstance(style.get(k), kind)]
    if style.get("version") != 8 or lacking:
        return style, "lacks " + ", ".join((["`version: 8`"] if style.get("version") != 8 else [])
                                           + [f"`{k}`" for k in lacking])
    return style, None


def source_field(source) -> str:
    """The field of a Mapbox GL source that names the GeoDataClass (/mapboxgl-style part 2): `geoDataClass` where a
    `vector`, `raster` or `raster-dem` source sets it, `data` for `geojson`, else `url`."""
    kind = source.get("type") if isinstance(source, dict) else None
    if kind in GEODATACLASS_SOURCES and isinstance(source, dict) and "geoDataClass" in source:
        return "geoDataClass"
    return "data" if kind == "geojson" else "url"


class Validator:
    def __init__(self, path: Path, snapshot: dict, resolve: bool = False):
        self.path = path
        self.snapshot = snapshot
        self.resolve = resolve
        self.texts = text_tables(snapshot)
        self.results: list[Result] = []
        if FINDINGS_JSON.is_file():
            self.finding_ids = {f["id"] for f in json.loads(FINDINGS_JSON.read_text(encoding="utf-8"))["findings"]}
        else:
            self.finding_ids = {f.id for f in automatic_findings(snapshot)}
        self.conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)

    # --- helpers ---

    def add(self, requirement: str, part: int | None, check: str, outcome: str, message: str,
            evidence: Iterable[str] = (), finding: str | None = None) -> None:
        evidence = list(evidence)
        if len(evidence) > MAX_EVIDENCE:
            evidence = evidence[:MAX_EVIDENCE] + [f"… and {len(evidence) - MAX_EVIDENCE} more"]
        self.results.append(Result(requirement, part, check, outcome, message, evidence,
                                   finding if finding in self.finding_ids else None))

    def tables(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}

    def columns(self, table: str) -> dict[str, tuple]:
        return {r[1]: r for r in self.conn.execute(f"PRAGMA table_info({quote(table)})")}

    def key(self, table: str) -> str:
        """The column that identifies a row: the single primary key column, else rowid."""
        keys = [name for name, r in self.columns(table).items() if r[5] > 0]
        return quote(keys[0]) if len(keys) == 1 else "rowid"

    def rows(self, sql: str, params: tuple = ()) -> list[tuple]:
        return self.conn.execute(sql, params).fetchall()

    def outcome(self, problems: list, otherwise: str = "holds") -> str:
        return "differs" if problems else otherwise

    # --- core GeoPackage ---

    def core(self) -> None:
        from gpkg_portrayal.vendor import validate_gpkg

        checker = validate_gpkg.GPKGChecker(str(self.path), abort_at_first_error=False, warning_msg=False,
                                            myprint=lambda *args: None)
        try:
            checker.check()
        except Exception as e:  # noqa: BLE001 - GDAL's checker can stop on anything it can't read; report, go on
            self.add(CORE, None, "gdal validate_gpkg", "not-checked", f"GDAL's validate_gpkg.py stopped: {e}")
            return
        for (req, message), count in Counter(checker.errors).items():
            if re.match(r"extension_name gpkg_\w+ not valid", message):
                message += " (GDAL accepts only the `gpkg_` extension names it knows)"
            if count > 1:
                message += f" ({count} times)"
            self.add(f"{CORE} Req {req}" if req else CORE, None, "gdal validate_gpkg", "differs", message)
        if not checker.errors:
            self.add(CORE, None, "gdal validate_gpkg", "holds", "GDAL's validate_gpkg.py reports no errors.")
        for warning in checker.warnings:
            self.add(CORE, None, "gdal warning", "unspecified", warning)
        if not validate_gpkg.has_gdal:
            self.add(CORE, None, "gdal bindings", "not-checked",
                     "Geometry WKB and gridded-coverage tiles weren't parsed: the GDAL Python bindings aren't installed.")

    def registration(self, present: set[str]) -> None:
        """GeoPackage 1.4 Req 59: every extension is registered in `gpkg_extensions`."""
        extension_tables = sorted(t for t in present if t.startswith("gpkgext_"))
        if not extension_tables:
            return
        registered: dict[str, set[str]] = {}
        if "gpkg_extensions" in present:
            for table, name in self.rows("SELECT table_name, extension_name FROM gpkg_extensions"):
                registered.setdefault(table, set()).add(name)
        missing = [t for t in extension_tables if t not in registered]
        names = sorted({n for t in extension_tables for n in registered.get(t, ())})
        self.add(f"{CORE} Req 59", None, "extension tables registered", self.outcome(missing),
                 f"`gpkgext_` tables without a row in `gpkg_extensions`: {', '.join(missing)}." if missing
                 else f"Every `gpkgext_` table has a row in `gpkg_extensions` ({', '.join(f'`{n}`' for n in names)}).")
        if names:
            self.add(f"{CORE} Req 59", None, "extension name", "unspecified",
                     f"Registered as {', '.join(f'`{n}`' for n in names)}: the documents don't name their extensions.",
                     finding="extension-declaration/styling")

    # --- each table the text defines ---

    def table(self, text: TextTable, present: set[str]) -> None:
        req, part, t = text.requirement, text.part, text.name
        if t not in present:
            referrers = sorted(o.name for o in self.texts.values()
                               if o.name in present and any(c.foreign_key == t for c in o.columns.values()))
            if referrers:
                self.add(req, part, "table", "differs",
                         f"There is no `{t}` table, but {', '.join(f'`{r}`' for r in referrers)} refer to it.")
            else:
                self.add(req, part, "table", "not-applicable", f"There is no `{t}` table.")
            return
        self.add(req, part, "table", "holds", f"`{t}` exists.")
        info = self.columns(t)
        key = self.key(t)

        missing = [c for c in text.columns if c not in info]
        self.add(req, part, "columns", self.outcome(missing),
                 f"Columns the text lists that `{t}` lacks: {', '.join(missing)}." if missing
                 else f"`{t}` has the {len(text.columns)} columns the text lists.")
        extra = [c for c in info if c not in text.columns]
        if extra:
            self.add(req, part, "extra columns", "unspecified",
                     f"Columns of `{t}` the text doesn't list: {', '.join(extra)}.",
                     finding=next((f"columns/{t}/{c}" for c in extra if f"columns/{t}/{c}" in self.finding_ids), None))

        problems = [f"`{c}` is not a primary key" for c, tc in text.columns.items()
                    if tc.primary_key and c in info and info[c][5] == 0]
        if any(tc.primary_key for tc in text.columns.values()):
            self.add(req, part, "primary key", self.outcome(problems),
                     "; ".join(problems) or "The primary key is where the text says.")

        declared = {r[3]: r[2] for r in self.conn.execute(f"PRAGMA foreign_key_list({quote(t)})")}
        problems, undeclared = [], []
        for c, tc in text.columns.items():
            if not tc.foreign_key or c not in info:
                continue
            target = tc.foreign_key
            if target not in present:
                problems.append(f"`{c}` refers to `{target}`, which doesn't exist")
                continue
            orphans = self.rows(f"SELECT {key}, {quote(c)} FROM {quote(t)} WHERE {quote(c)} IS NOT NULL "
                                f"AND {quote(c)} NOT IN (SELECT {self.key(target)} FROM {quote(target)})")
            problems += [f"row {k}: `{c}` = {v} is not in `{target}`" for k, v in orphans]
            if declared.get(c) != target:
                undeclared.append(c)
        if any(tc.foreign_key for tc in text.columns.values()):
            self.add(req, part, "foreign keys", self.outcome(problems),
                     "Values that refer to rows that don't exist." if problems
                     else "Every value refers to a row that exists.", problems)
        if undeclared:
            self.add(req, part, "foreign key constraints", "unspecified",
                     f"No FOREIGN KEY constraint is declared on {', '.join(f'`{c}`' for c in undeclared)}; "
                     "the text says “a foreign key” without saying whether it is declared.")

        problems = []
        for c, tc in text.columns.items():
            if tc.blob and c in info:
                if info[c][2].upper() != "BLOB":
                    problems.append(f"`{c}` is declared {info[c][2] or 'without a type'}")
                problems += [f"row {k}: `{c}` holds {kind}" for k, kind in self.rows(
                    f"SELECT {key}, typeof({quote(c)}) FROM {quote(t)} "
                    f"WHERE {quote(c)} IS NOT NULL AND typeof({quote(c)}) != 'blob'")]
        if any(tc.blob for tc in text.columns.values()):
            self.add(req, part, "BLOB columns", self.outcome(problems),
                     "The text says these are BLOBs." if problems else "The BLOB columns hold BLOBs.", problems)

        for unique_part in sorted({tc.unique_part or part for tc in text.columns.values()
                                   if tc.unique and not tc.primary_key}):
            problems, shown = [], []
            for c, tc in text.columns.items():
                if tc.unique and not tc.primary_key and (tc.unique_part or part) == unique_part and c in info:
                    shown.append(c)
                    problems += [f"{n} rows have `{c}` = {v!r}" for v, n in self.rows(
                        f"SELECT {quote(c)}, count(*) FROM {quote(t)} WHERE {quote(c)} IS NOT NULL "
                        f"GROUP BY {quote(c)} HAVING count(*) > 1")]
            if shown:
                self.add(req, unique_part, "unique values", self.outcome(problems),
                         "The text says these values are unique." if problems
                         else "The values the text calls unique are.", problems)

        for c, tc in text.columns.items():
            if not tc.optional and not tc.primary_key and c in info:
                nulls = [str(r[0]) for r in self.rows(f"SELECT {key} FROM {quote(t)} WHERE {quote(c)} IS NULL")]
                if nulls:
                    self.add(req, part, "NULL values", "unspecified",
                             f"`{c}` is NULL in {len(nulls)} rows; the text doesn't call it optional.",
                             [f"row {k}" for k in nulls], finding=f"nullable/{t}/{c}")

    def uris(self, present: set[str]) -> None:
        """Columns the text calls a URI: their syntax, whether they resolve (--resolve), and the recommendations."""
        for text in self.texts.values():
            t = text.name
            if t not in present:
                continue
            info, key = self.columns(t), self.key(t)
            for c, tc in text.columns.items():
                if "URI" not in tc.text or c not in info:
                    continue
                values = self.rows(f"SELECT {key}, {quote(c)} FROM {quote(t)} WHERE {quote(c)} IS NOT NULL")
                bad = [f"row {k}: {v!r}" for k, v in values if not (isinstance(v, str) and URI.match(v))]
                self.add(text.requirement, text.part, f"`{c}` is a URI", self.outcome(bad),
                         f"Values of `{t}.{c}` that aren't URIs." if bad else f"The values of `{t}.{c}` are URIs.", bad)
                if values and not self.resolve:
                    self.add(text.requirement, text.part, f"`{c}` resolves", "not-checked",
                             f"Whether the values of `{t}.{c}` resolve: run with --resolve.")
                elif values:
                    self.resolvable(text, c, [(k, v) for k, v in values if isinstance(v, str)])
                if (rec := URI_RECOMMENDATIONS.get(t)) and rec in self.snapshot["requirements"]:
                    duplicates = [f"{n} rows have {v!r}" for v, n in Counter(v for _, v in values).items() if n > 1]
                    self.add(rec, 2, "unique URIs", self.outcome(duplicates),
                             "URIs that are not unique." if duplicates else "The URIs are unique.", duplicates)

    def resolvable(self, text: TextTable, column: str, values: list[tuple]) -> None:
        problems, skipped = [], Counter()
        for k, uri in values:
            scheme = uri.split(":", 1)[0].lower()
            if scheme not in ("http", "https"):
                skipped[scheme] += 1
                continue
            try:
                request = urllib.request.Request(uri, method="HEAD", headers={"User-Agent": "gpkg-portrayal-check"})
                try:
                    urllib.request.urlopen(request, timeout=10).close()
                except urllib.error.HTTPError as e:
                    if e.code not in (405, 501):
                        raise
                    request = urllib.request.Request(uri, headers={"User-Agent": "gpkg-portrayal-check"})
                    urllib.request.urlopen(request, timeout=10).close()
            except (urllib.error.URLError, OSError, ValueError) as e:
                problems.append(f"row {k}: {uri} ({e})")
        checked = len(values) - sum(skipped.values())
        if checked:
            self.add(text.requirement, text.part, f"`{column}` resolves", self.outcome(problems),
                     "URIs that don't resolve." if problems else f"The {checked} http(s) URIs resolve.", problems)
        if skipped:
            self.add(text.requirement, text.part, f"`{column}` resolves", "not-checked",
                     "URIs with schemes that can't be looked up: "
                     + ", ".join(f"`{s}` ({n})" for s, n in sorted(skipped.items())) + ".")

    # --- what the column lists can't say ---

    def fonts(self, present: set[str]) -> None:
        t = "gpkgext_fonts"
        if t not in present or not {"font", "glyphs"} <= set(self.columns(t)):
            return
        rows = self.rows(f"SELECT {self.key(t)}, font, glyphs FROM {t}")
        neither = [f"row {k}" for k, font, glyphs in rows if font is None and glyphs is None]
        self.add(FONTS, 2, "font or glyphs", self.outcome(neither),
                 "Rows with neither `font` nor `glyphs`." if neither else "Every row has `font` or `glyphs`.", neither)

        problems, collections = [], []
        for k, font, _ in rows:
            if (data := as_bytes(font)) is None:
                continue
            if data[:4] == b"ttcf":
                collections.append(f"row {k}")
            elif data[:4] not in FONT_SIGNATURES:
                problems.append(f"row {k}: {describe_font_blob(data)}")
        if any(font is not None for _, font, _ in rows):
            self.add(FONTS, 1, "font is TrueType or OpenType", self.outcome(problems),
                     "Fonts that are neither TrueType nor OpenType." if problems
                     else "The fonts have a TrueType or OpenType signature.", problems)
        if collections:
            self.add(FONTS, 1, "font collections", "unspecified",
                     "Font collections (`ttcf`): the text says “the TrueType or OpenType font”.", collections)

        problems, in_folders = [], []
        for k, _, glyphs in rows:
            if (data := as_bytes(glyphs)) is None:
                continue
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    names = [n for n in z.namelist() if not n.endswith("/")]
            except zipfile.BadZipFile:
                problems.append(f"row {k}: not a zip file")
                continue
            problems += [f"row {k}: {n}" for n in names if not GLYPH_RANGE.match(n.rsplit("/", 1)[-1])]
            in_folders += [f"row {k}: {n}" for n in names if "/" in n]
        if any(glyphs is not None for _, _, glyphs in rows):
            self.add(FONTS, 1, "glyphs zip", self.outcome(problems),
                     "`glyphs` that aren't a zip of `{rangeLo-rangeHi}.pbf` files." if problems
                     else "`glyphs` are zips of `{rangeLo-rangeHi}.pbf` files.", problems)
        if in_folders:
            self.add(FONTS, 1, "glyphs in folders", "unspecified",
                     "Glyph files inside folders of the zip: the text speaks of filenames within the zip.", in_folders)

    def symbol_content(self, present: set[str]) -> None:
        t = "gpkgext_symbol_content"
        if t not in present or not {"format", "content"} <= set(self.columns(t)):
            return
        rows = self.rows(f"SELECT {self.key(t)}, format, content FROM {t}")
        bad = [f"row {k}: {f!r}" for k, f, _ in rows if not (isinstance(f, str) and MEDIA_TYPE.match(f))]
        self.add(SYMBOL_CONTENT, 1, "format is a media type", self.outcome(bad),
                 "Formats that aren't media types." if bad else "The formats are media types.", bad)
        mismatched, unknown = [], Counter()
        for k, media_type, content in rows:
            data = as_bytes(content)
            if not isinstance(media_type, str) or data is None:
                continue
            matches = content_matches(media_type, data)
            if matches is None:
                unknown[media_type] += 1
            elif not matches:
                mismatched.append(f"row {k}: not {media_type}")
        if rows:
            self.add(SYMBOL_CONTENT, 1, "content matches format", self.outcome(mismatched),
                     "Content that isn't what its format says." if mismatched
                     else "The content is what its format says.", mismatched)
        if unknown:
            self.add(SYMBOL_CONTENT, 1, "content matches format", "not-checked",
                     "Formats whose content isn't checked: " + ", ".join(f"{m} ({n})" for m, n in unknown.items()) + ".")

    def symbol_images(self, present: set[str]) -> None:
        t, content = "gpkgext_symbol_images", "gpkgext_symbol_content"
        needed = {"content_id", "width", "height", "offset_x", "offset_y"}
        if t not in present or not needed <= set(self.columns(t)):
            return
        rows = self.rows(f"SELECT {self.key(t)}, content_id, width, height, offset_x, offset_y FROM {t} "
                         "WHERE offset_x IS NOT NULL OR offset_y IS NOT NULL")
        if not rows:
            return
        unsized = [f"row {k}" for k, _, w, h, _, _ in rows if w is None or h is None]
        self.add(SYMBOL_IMAGES, 1, "sprites have a size", self.outcome(unsized),
                 "Sprite entries (with an offset) without `width` or `height`." if unsized
                 else "Every sprite entry has `width` and `height`.", unsized)
        if content not in present or "content" not in self.columns(content):
            return
        outside, unknown = [], []
        for k, content_id, w, h, x, y in rows:
            if w is None or h is None:
                continue
            found = self.rows(f"SELECT content FROM {content} WHERE {self.key(content)} = ?", (content_id,))
            size = png_size(as_bytes(found[0][0]) or b"") if found else None
            if size is None:
                unknown.append(f"row {k}")
            elif (x or 0) < 0 or (y or 0) < 0 or (x or 0) + w > size[0] or (y or 0) + h > size[1]:
                outside.append(f"row {k}: {w}×{h} at ({x}, {y}) on a {size[0]}×{size[1]} sheet")
        if len(unknown) < len(rows):
            self.add(SYMBOL_IMAGES, 1, "sprites inside the sheet", self.outcome(outside),
                     "Sprite rectangles outside their sheet." if outside else "The sprite rectangles fit their sheets.",
                     outside)
        if unknown:
            self.add(SYMBOL_IMAGES, 1, "sprites inside the sheet", "not-checked",
                     "Sprites on sheets that aren't PNG: their size isn't read.", unknown)

    def style_sheets(self, present: set[str]) -> None:
        t = "gpkgext_stylesheets"
        if t not in present or "format" not in self.columns(t):
            return
        formats = Counter(f for (f,) in self.rows(f"SELECT format FROM {t}"))
        unnamed = {f: n for f, n in formats.items() if f not in NAMED_FORMATS}
        if unnamed:
            self.add(STYLE_SHEETS, 1, "format values", "unspecified",
                     "Formats the text doesn't name (it names `mbstyle` and `sld`, as examples): "
                     + ", ".join(f"`{f}` ({n})" for f, n in unnamed.items()) + ".", finding="missing/format-values")
        others = {f: n for f, n in formats.items() if f not in MAPBOXGL_FORMATS}
        if others:
            self.add(STYLE_SHEETS, 1, "content", "not-checked",
                     "The document has no requirements yet for the content of these style sheets: "
                     + ", ".join(f"`{f}` ({n})" for f, n in others.items()) + ".", finding="missing/encoding-clauses")

    def mapboxgl(self, present: set[str]) -> None:
        t = "gpkgext_stylesheets"
        if t not in present or not {"format", "stylesheet"} <= set(self.columns(t)):
            return
        marks = ", ".join("?" * len(MAPBOXGL_FORMATS))
        rows = self.rows(f"SELECT {self.key(t)}, stylesheet FROM {t} WHERE format IN ({marks})",
                         tuple(MAPBOXGL_FORMATS))
        if not rows:
            self.add(MAPBOXGL, None, "Mapbox GL style sheets", "not-applicable",
                     "No style sheet has the format `mbstyle`.")
            return
        styles, problems = {}, []
        for k, data in rows:
            style, problem = mapbox_problem(as_bytes(data) or b"")
            if problem:
                problems.append(f"row {k}: {problem}")
            if isinstance(style, dict):
                styles[k] = style
        self.add(MAPBOXGL, 1, "is a Mapbox GL style", self.outcome(problems),
                 "Style sheets with the format `mbstyle` (taken to be Mapbox GL; the text doesn't say which value "
                 "they use) that aren't Mapbox GL styles." if problems
                 else "The style sheets with the format `mbstyle` are Mapbox GL styles.", problems)

        classes: set[str] = set()
        annotations, references = "gpkgext_semantic_annotations", "gpkgext_sa_reference"
        if {annotations, references} <= present:
            classes = {u for (u,) in self.rows(
                f"SELECT DISTINCT a.uri FROM {annotations} a JOIN {references} r ON r.sa_id = a.{self.key(annotations)}"
                " WHERE lower(a.type) = 'geodataclass' AND a.uri IS NOT NULL")}
        problems, source_classes = [], {}  # source_classes: (row, source name) -> its GeoDataClass, where it has one
        for k, style in styles.items():
            sources = style.get("sources") if isinstance(style.get("sources"), dict) else {}
            for name, source in sources.items():
                field = source_field(source)
                value = source.get(field) if isinstance(source, dict) else None
                if not value:
                    problems.append(f"row {k}: source `{name}` has no `{field}`"
                                    + (" (`geoDataClass` is for `vector`, `raster` and `raster-dem` sources)"
                                       if isinstance(source, dict) and "geoDataClass" in source
                                       and field != "geoDataClass" else ""))
                elif not isinstance(value, str):
                    problems.append(f"row {k}: source `{name}` has a `{field}` that is not a string")
                elif value not in classes:
                    problems.append(f"row {k}: source `{name}` has the `{field}` {value}, which annotates nothing here "
                                    "as a GeoDataClass")
                else:
                    source_classes[k, name] = value
        if styles:
            self.add(MAPBOXGL, 2, "source refers to a GeoDataClass", self.outcome(problems),
                     "Sources whose `url` (`data` for `geojson`, `geoDataClass` where a `vector`, `raster` or "
                     "`raster-dem` source sets it) isn't a GeoDataClass that semantic annotations associate with "
                     "data here (annotations of `type` GeoDataClass, the value 24-049 names in a note)." if problems
                     else "Each source refers to a GeoDataClass that annotates data here, by `url`, `data` or "
                     "`geoDataClass` as its type asks.", problems)
        self.source_layers(styles, source_classes, present)

        content = "gpkgext_symbol_content"
        uris = {u for (u,) in self.rows(f"SELECT uri FROM {content}")} if content in present \
            and "uri" in self.columns(content) else set()
        unmatched = [f"row {k}: {s['sprite']!r}" for k, s in styles.items()
                     if isinstance(s.get("sprite"), str) and s["sprite"] not in uris]
        if unmatched:
            self.add(MAPBOXGL, None, "sprite", "unspecified",
                     "`sprite` values that match no `gpkgext_symbol_content.uri`; the text suggests the match only "
                     "with an “e.g.” in /symbol-content.", unmatched)

    def feature_types(self, geodataclass: str, present: set[str]) -> set[str]:
        """The feature types of the data a GeoDataClass annotates (/mapboxgl-style part 3): the `table_name` of a
        features row of `gpkg_contents`, the `name` of a `gpkgext_vt_layers` row, and the layers of a tile table."""
        annotations, references = "gpkgext_semantic_annotations", "gpkgext_sa_reference"
        vt = "gpkgext_vt_layers"
        has_vt = vt in present and {"name", "table_name"} <= set(self.columns(vt))
        types: set[str] = set()
        for table, column, value in self.rows(
                f"SELECT r.table_name, r.key_column_name, r.key_value FROM {references} r JOIN {annotations} a "
                f"ON r.sa_id = a.{self.key(annotations)} WHERE lower(a.type) = 'geodataclass' AND a.uri = ?",
                (geodataclass,)):
            if table not in ("gpkg_contents", vt) or table not in present:
                continue
            info = self.columns(table)
            target = "rowid" if isinstance(column, str) and column.lower() in ROWID else quote(column or "")
            if target != "rowid" and column not in info:
                continue
            if table == vt:
                types.update(n for (n,) in self.rows(f"SELECT name FROM {vt} WHERE {target} = ?", (value,)))
            else:
                for name, data_type in self.rows(f"SELECT table_name, data_type FROM gpkg_contents WHERE {target} = ?",
                                                 (value,)):
                    if data_type == "features":
                        types.add(name)
                    elif has_vt:
                        types.update(n for (n,) in self.rows(f"SELECT name FROM {vt} WHERE table_name = ?", (name,)))
        return types

    def source_layers(self, styles: dict, source_classes: dict, present: set[str]) -> None:
        """/mapboxgl-style parts 3 and 4: `source-layer` names a feature type of the source's GeoDataClass, and a
        layer of a source with several feature types sets it."""
        layers = [(k, layer, source_classes.get((k, layer.get("source"))))
                  for k, style in styles.items() if isinstance(style.get("layers"), list)
                  for layer in style["layers"] if isinstance(layer, dict)]
        types: dict[str, set[str]] = {}
        for _, _, cls in layers:
            if cls and cls not in types:
                types[cls] = self.feature_types(cls, present)

        setting = [(k, layer, cls) for k, layer, cls in layers if "source-layer" in layer]
        if not setting:
            self.add(MAPBOXGL, 3, "source-layer", "not-applicable", "No layer sets `source-layer`.")
        else:
            problems, unknown = [], []
            for k, layer, cls in setting:
                where = f"row {k}: layer {layer.get('id')!r} has `source-layer` {layer['source-layer']!r}"
                if not cls:
                    unknown.append(f"{where}; its source doesn't refer to a GeoDataClass here")
                elif not types[cls]:
                    unknown.append(f"{where}; no feature types were found for {cls}")
                elif layer["source-layer"] not in types[cls]:
                    problems.append(f"{where}, which is not a feature type of {cls} "
                                    f"({', '.join(sorted(types[cls])[:5])}{', …' if len(types[cls]) > 5 else ''})")
            if len(unknown) < len(setting):
                self.add(MAPBOXGL, 3, "source-layer is a feature type", self.outcome(problems),
                         "`source-layer` values that aren't a feature type of the GeoDataClass of the layer's source."
                         if problems else "Each `source-layer` is a feature type of its source's GeoDataClass.",
                         problems)
            if unknown:
                self.add(MAPBOXGL, 3, "source-layer is a feature type", "not-checked",
                         "Layers whose feature types couldn't be found.", unknown)

        several = {c for c, t in types.items() if len(t) > 1}
        if not several:
            self.add(MAPBOXGL, 4, "source-layer where several feature types", "not-applicable",
                     "No source's GeoDataClass has more than one feature type here.")
            return
        open_ = [f"row {k}: layer {layer.get('id')!r} of a source with {len(types[cls])} feature types" for k, layer, cls
                 in layers if cls in several and "source-layer" not in layer]
        if open_:
            self.add(MAPBOXGL, 4, "source-layer where several feature types", "not-checked",
                     "Layers without `source-layer` whose source has more than one feature type: whether such a layer "
                     "portrays only one of them depends on its `filter` and the data, which isn't decided here.", open_)
        else:
            self.add(MAPBOXGL, 4, "source-layer where several feature types", "holds",
                     "Every layer of a source with more than one feature type sets `source-layer`.")

    def spec_sql(self, keyword: str) -> str | None:
        """The example SQL of /symbol-styles whose title has `keyword`, as the snapshot has it."""
        for example in (self.snapshot["requirements"].get(SYMBOL_STYLES) or {}).get("examples", []):
            if keyword in example["title"]:
                return example["sql"]
        return None

    def symbol_styles(self, present: set[str]) -> None:
        """/symbol-styles, with the informative SQL that follows it: the view `style_symbols`, the lookup query and
        the uniqueness query run as the text gives them, in a temporary view that leaves the file as it is."""
        symbols, styles = "gpkgext_symbols", "gpkgext_styles"
        annotations, references = "gpkgext_semantic_annotations", "gpkgext_sa_reference"
        view, lookup, uniqueness = (self.spec_sql(k) for k in ("view", "looking up", "not unique"))
        if symbols not in present or not {"id", "symbol"} <= set(self.columns(symbols)) or not (view and lookup
                                                                                           and uniqueness):
            self.add(SYMBOL_STYLES, None, "symbols", "not-applicable", f"There is no usable `{symbols}` table.")
            return
        associated = {annotations, references} <= present and {"sa_id", "table_name", "key_column_name", "key_value"} \
            <= set(self.columns(references)) and {"id", "type"} <= set(self.columns(annotations))
        if associated:
            self.conn.execute(view.replace("CREATE VIEW", "CREATE TEMP VIEW", 1))
        else:  # no annotations: no symbol is associated with a style
            self.conn.execute("CREATE TEMP VIEW style_symbols AS SELECT NULL AS style_id, NULL AS symbol_id WHERE 0")
        style_ids = [i for (i,) in self.rows(f"SELECT id FROM {styles}")] if styles in present \
            and "id" in self.columns(styles) else []

        # part 1: the symbols associated with Style annotations, and how
        if not associated:
            self.add(SYMBOL_STYLES, 1, "symbols of a style", "not-applicable",
                     "There are no semantic annotations here, so no symbol is associated with a style.")
        else:
            found = self.rows("SELECT DISTINCT sy.sa_id, sy.key_value FROM gpkgext_sa_reference sy JOIN "
                              "gpkgext_semantic_annotations a ON a.id = sy.sa_id AND a.type = 'Style' "
                              "WHERE sy.table_name = 'gpkgext_symbols'")
            other = [f"annotation {a}: a reference with key column {c!r}, key {v!r}" for a, c, v in self.rows(
                "SELECT DISTINCT sy.sa_id, sy.key_column_name, sy.key_value FROM gpkgext_sa_reference sy JOIN "
                "gpkgext_semantic_annotations a ON a.id = sy.sa_id AND a.type = 'Style' "
                "WHERE sy.table_name = 'gpkgext_symbols' AND coalesce(sy.key_column_name, '') != 'id'")]
            count = len(found)
            self.add(SYMBOL_STYLES, 1, "symbols of a style", "not-checked",
                     f"Which styles a symbol is meant for isn't recorded: {count} symbol reference(s) in Style "
                     "annotations were found (through the view `style_symbols`, whose key column is `id`).")
            if other:
                self.add(SYMBOL_STYLES, 1, "key column of symbol references", "unspecified",
                         "References to symbols in a Style annotation through another key column than `id`: the "
                         "text allows any key column (`/req/geopackage-semantic/sa-reference`), the example view "
                         "reads only `id`.", other)

        # part 2: at most one Style annotation per style
        if associated and styles in present:
            many = self.rows("SELECT st.key_value, count(DISTINCT st.sa_id) FROM gpkgext_sa_reference st JOIN "
                             "gpkgext_semantic_annotations a ON a.id = st.sa_id AND a.type = 'Style' "
                             "WHERE st.table_name = 'gpkgext_styles' AND st.key_column_name = 'id' "
                             "GROUP BY st.key_value HAVING count(DISTINCT st.sa_id) > 1")
            problems = [f"style {k} is associated with {n} Style annotations" for k, n in many]
            self.add(SYMBOL_STYLES, 2, "one Style annotation per style", self.outcome(problems),
                     "Styles with more than one semantic annotation of the `Style` type." if problems
                     else "No style has more than one semantic annotation of the `Style` type.", problems)

            # part 3: exactly one style per Style annotation
            bad = self.rows("SELECT a.id, count(DISTINCT CASE WHEN st.table_name = 'gpkgext_styles' "
                            "AND st.key_column_name = 'id' THEN st.key_value END) AS n FROM "
                            "gpkgext_semantic_annotations a LEFT JOIN gpkgext_sa_reference st ON st.sa_id = a.id "
                            "WHERE a.type = 'Style' GROUP BY a.id HAVING n != 1")
            kinds = self.rows("SELECT count(*) FROM gpkgext_semantic_annotations WHERE type = 'Style'")[0][0]
            problems = [f"annotation {i} is associated with {n} styles" for i, n in bad]
            if kinds:
                self.add(SYMBOL_STYLES, 3, "one style per Style annotation", self.outcome(problems),
                         "Semantic annotations of the `Style` type that are associated with no style, or with more "
                         "than one." if problems
                         else f"Each of the {kinds} semantic annotations of the `Style` type has exactly one style.",
                         problems)
            else:
                self.add(SYMBOL_STYLES, 3, "one style per Style annotation", "not-applicable",
                         "There are no semantic annotations of the `Style` type.")
        else:
            for part in (2, 3):
                self.add(SYMBOL_STYLES, part, "Style annotations", "not-applicable",
                         "There are no semantic annotations or no styles here.")

        # part 4: a symbol with no Style annotation is available to every style (the lookup finds it, or the
        # symbol of the same name that the style has of its own)
        shared = self.rows("SELECT id, symbol FROM gpkgext_symbols WHERE id NOT IN (SELECT symbol_id FROM style_symbols "
                           "WHERE symbol_id IS NOT NULL)")
        if not shared or not style_ids:
            self.add(SYMBOL_STYLES, 4, "shared symbols", "not-applicable",
                     "There are no symbols without a Style annotation." if not shared else "There are no styles.")
        else:
            problems = [f"style {i}: the symbol {name!r} (id {sid}) is not found"
                        for i in style_ids for sid, name in shared
                        if not self.rows(lookup, {"style_id": i, "symbol": name})]
            self.add(SYMBOL_STYLES, 4, "shared symbols", self.outcome(problems),
                     "Symbols not associated with a Style annotation that the lookup doesn't find for a style."
                     if problems else f"The lookup finds each of the {len(shared)} symbols without a Style annotation "
                     f"for each of the {len(style_ids)} styles.", problems)

        # part 5: the symbol names are unique per Style annotation, and among the symbols with none
        duplicates = self.rows(uniqueness)
        problems = [f"{n} symbols named {name!r} " + (f"for style {sid}" if sid is not None else
                                                      "that have no Style annotation") for name, sid, n in duplicates]
        self.add(SYMBOL_STYLES, 5, "symbol names are unique", self.outcome(problems),
                 "Symbol names that occur more than once for a style, or among the symbols no Style annotation "
                 "covers (the text's own query returns these rows)." if problems
                 else "The text's own query for non-unique symbol names returns no rows.", problems)

    def sa_reference(self, present: set[str]) -> None:
        t = "gpkgext_sa_reference"
        if t not in present or not {"table_name", "key_column_name", "key_value"} <= set(self.columns(t)):
            return
        problems = []
        for k, table, column, value in self.rows(f"SELECT rowid, table_name, key_column_name, key_value FROM {t}"):
            if table not in present:
                problems.append(f"row {k}: there is no table {table!r}")
                continue
            info = self.columns(table)
            if isinstance(column, str) and column.lower() in ROWID:
                target = "rowid"
            elif column in info:
                target = quote(column)
                if "INT" not in info[column][2].upper():
                    problems.append(f"row {k}: `{table}.{column}` is declared {info[column][2] or 'without a type'}, "
                                    "not as an integer column")
            else:
                problems.append(f"row {k}: `{table}` has no column {column!r}")
                continue
            if not self.rows(f"SELECT 1 FROM {quote(table)} WHERE {target} = ?", (value,)):
                problems.append(f"row {k}: `{table}` has no row with `{column}` = {value!r}")
        self.add(SA_REFERENCE, 1, "references", self.outcome(problems),
                 "References to tables, columns or rows that don't exist." if problems
                 else "Each reference names a table, an integer key column and a row that exist.", problems)

    # --- all of it ---

    def run(self) -> list[Result]:
        self.core()
        present = self.tables()
        for text in self.texts.values():
            self.table(text, present)
        self.uris(present)
        self.fonts(present)
        self.symbol_content(present)
        self.symbol_images(present)
        self.style_sheets(present)
        self.mapboxgl(present)
        self.symbol_styles(present)
        self.sa_reference(present)
        self.registration(present)
        self.conn.close()
        order = {ident: i for i, ident in enumerate(self.snapshot["requirements"])}
        position = {id(r): i for i, r in enumerate(self.results)}
        self.results.sort(key=lambda r: (order.get(r.requirement, len(order)), r.requirement, r.part or 0,
                                         position[id(r)]))
        return self.results


def validate(path: Path, snapshot: dict | None = None, resolve: bool = False) -> list[Result]:
    return Validator(path, snapshot or load_snapshot(), resolve).run()


def render_text(path: Path, snapshot: dict, results: list[Result]) -> str:
    counts = Counter(r.outcome for r in results)
    out = [f"{path}: checked against opengeospatial/geopackage {snapshot['branch']} @ {snapshot['commit']}",
           ", ".join(f"{counts[o]} {o}" for o in OUTCOMES)]
    current = None
    for r in results:
        if r.requirement != current:
            current = r.requirement
            description = (snapshot["requirements"].get(r.requirement) or {}).get("description")
            out += ["", r.requirement + (f"  ({description})" if description else "")]
        part = f"part {r.part}" if r.part else ""
        out.append(f"  {r.outcome:<15} {part:<7} {r.check}: {r.message}")
        out += [f"  {'':<15} {'':<7}   {e}" for e in r.evidence]
        if r.finding:
            out.append(f"  {'':<15} {'':<7}   finding on the text: {r.finding}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("gpkg", type=Path)
    parser.add_argument("--json", type=Path, help="also write the results as JSON")
    parser.add_argument("--resolve", action="store_true", help="look up http(s) URIs (sends HEAD requests)")
    parser.add_argument("--strict", action="store_true", help="exit with 1 if anything differs")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):  # the Windows console is not UTF-8 by default
        sys.stdout.reconfigure(encoding="utf-8")
    if not args.gpkg.is_file():
        print(f"{args.gpkg} doesn't exist", file=sys.stderr)
        return 2
    snapshot = load_snapshot()
    results = validate(args.gpkg, snapshot, args.resolve)
    print(render_text(args.gpkg, snapshot, results), end="")
    if args.json:
        args.json.write_text(json.dumps({
            "file": str(args.gpkg), "branch": snapshot["branch"], "commit": snapshot["commit"],
            "counts": dict(Counter(r.outcome for r in results)), "results": [asdict(r) for r in results],
        }, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 1 if args.strict and any(r.outcome == "differs" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
