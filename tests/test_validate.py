"""Tests for gpkg_portrayal.validate and gpkg_portrayal.build: every case in cases/ is built on the base GeoPackage
and checked against what its header expects."""

import json
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

from gpkg_portrayal import build
from gpkg_portrayal import validate as v
from gpkg_portrayal.spec_model import load_snapshot

SNAPSHOT = load_snapshot()


@pytest.fixture(scope="module")
def base(tmp_path_factory) -> Path:
    return build.build_base(tmp_path_factory.mktemp("base") / "base.gpkg", SNAPSHOT)


@pytest.mark.parametrize("case_path", build.all_cases(), ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_case(case_path, tmp_path):
    case = build.read_case(case_path)
    assert case.breaks, f"{case_path.name} has no '-- breaks:' line"
    assert case.expect, f"{case_path.name} has no '-- expect:' line"
    path = build.build_case(case, tmp_path / f"{case_path.stem}.gpkg", SNAPSHOT)
    results = v.validate(path, SNAPSHOT)
    report = v.render_text(path, SNAPSHOT, results)

    differs = {(r.requirement, r.part) for r in results if r.outcome == "differs"}
    expected = {(e.requirement, e.part) for e in case.expect if e.outcome == "differs"}
    assert differs == expected, report
    for e in case.expect:
        if e.outcome != "differs":
            assert any((r.outcome, r.requirement, r.part) == (e.outcome, e.requirement, e.part) for r in results), (
                f"expected {e}\n{report}")
    assert all(r.outcome in v.OUTCOMES for r in results)


def test_every_requirement_is_checked_on_the_base(base):
    results = v.validate(base, SNAPSHOT)
    checked = {r.requirement for r in results}
    requirements = {i for i, r in SNAPSHOT["requirements"].items() if r["kind"] == "requirement"}
    assert requirements <= checked
    assert not [r for r in results if r.outcome == "differs"]


def test_findings_are_named(base):
    results = v.validate(base, SNAPSHOT)
    title = next(r for r in results if r.check == "extra columns")
    assert (title.requirement, title.outcome, title.finding) == (
        "/req/geopackage-styling/symbols", "unspecified", "columns/gpkgext_symbols/title")


def test_read_case(tmp_path):
    path = tmp_path / "case.sql"
    path.write_text("-- breaks: something\n-- expect: differs /req/x/y part 2\n-- expect: differs GeoPackage 1.4 Req 59"
                    "\n-- expect: not-applicable /req/x/z\n-- expect: differs GeoPackage 1.4 Req 7  (a comment)"
                    "\n-- expect: differs /req/x/w part 1 (another)\nUPDATE t SET a = 1;\n", encoding="utf-8")
    case = build.read_case(path)
    assert case.breaks == "something"
    assert [(e.outcome, e.requirement, e.part) for e in case.expect] == [
        ("differs", "/req/x/y", 2), ("differs", "GeoPackage 1.4 Req 59", None), ("not-applicable", "/req/x/z", None),
        ("differs", "GeoPackage 1.4 Req 7", None), ("differs", "/req/x/w", 1)]


def test_content_sniffing():
    assert v.png_size(build.sprite_sheet()) == (16, 8)
    assert v.png_size(b"GIF89a") is None
    assert v.content_matches("image/png", build.sprite_sheet()) is True
    assert v.content_matches("IMAGE/SVG+XML", build.SVG_MARKER) is True
    assert v.content_matches("image/svg+xml", b"<html/>") is False
    assert v.content_matches("image/svg+xml", b"<svg") is False
    assert v.content_matches("image/gif", b"GIF89a") is None


def test_describe_font_blob():
    import gzip
    import io
    import zipfile

    ttf = b"\x00\x01\x00\x00rest"
    assert v.describe_font_blob(ttf) == "TrueType"
    assert v.describe_font_blob(b"OTTO") == "OpenType"
    assert v.describe_font_blob(b"wOF2....") == "WOFF2"
    assert v.describe_font_blob(gzip.compress(ttf)) == "TrueType, gzipped"
    page = b"\n\n<!DOCTYPE html>\n<html><head><title>NotoSans-Bold.ttf at master\n \xc2\xb7 fonts</title></head></html>"
    assert v.describe_font_blob(gzip.compress(page)) == "an HTML page titled “NotoSans-Bold.ttf at master · fonts”, gzipped"
    assert v.describe_font_blob(gzip.compress(gzip.compress(ttf))).startswith("something that starts with")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a.ttf", ttf)
        z.writestr("b.ttf", ttf)
    assert v.describe_font_blob(buf.getvalue()) == "a zip of 2 files (a.ttf, b.ttf)"
    assert v.describe_font_blob(b"\x1f\x8bbroken") == "a gzip stream that doesn't decompress"


def test_mapbox_problem():
    assert v.mapbox_problem(build.mapbox_style())[1] is None
    assert v.mapbox_problem(b'{"version": 7, "sources": {}}')[1] == "lacks `version: 8`, `layers`"
    assert v.mapbox_problem(b"[]")[1] == "not a JSON object"
    problem = v.mapbox_problem(b"{")[1]
    assert problem is not None and problem.startswith("not JSON")


def test_resolve_without_network(base, monkeypatch):
    def urlopen(request, **_):
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", Message(), None)

    monkeypatch.setattr(v.urllib.request, "urlopen", urlopen)
    results = v.validate(base, SNAPSHOT, resolve=True)
    resolves = {(r.requirement, r.outcome) for r in results if r.check == "`uri` resolves"}
    assert resolves == {
        ("/req/geopackage-styling/styles", "not-checked"),  # gpkgstyle: URIs can't be looked up
        ("/req/geopackage-styling/symbols", "not-checked"),
        ("/req/geopackage-semantic/semantic-annotations", "differs"),  # https://example.org/… gave 404 here
    }


def test_main(base, tmp_path, capsys):
    out = tmp_path / "results.json"
    assert v.main([str(base), "--json", str(out), "--strict"]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["counts"].get("differs", 0) == 0 and data["results"]
    assert "GeoPackage 1.4 Req 59" in capsys.readouterr().out

    broken = build.build_case(build.CASES / "fonts" / "neither-font-nor-glyphs.sql", tmp_path / "broken.gpkg",
                              SNAPSHOT)
    assert v.main([str(broken), "--strict"]) == 1
    assert v.main([str(tmp_path / "missing.gpkg")]) == 2


def result(results, requirement, part, check=None):
    return next(r for r in results if (r.requirement, r.part) == (requirement, part) and check in (None, r.check))


def test_symbol_styles_run_the_texts_own_sql(base):
    """The checks of /symbol-styles use the informative SQL that follows it, as the snapshot has it."""
    results = v.validate(base, SNAPSHOT)
    req = "/req/geopackage-styling/symbol-styles"
    assert [(r.part, r.outcome) for r in results if r.requirement == req] == [
        (1, "not-checked"), (2, "holds"), (3, "holds"), (4, "holds"), (5, "holds")]
    assert "1 symbols without a Style annotation" in result(results, req, 4).message
    sql = {e["title"].split(" (")[0][:30]: e["sql"] for e in SNAPSHOT["requirements"][req]["examples"]}
    assert any("style_symbols" in s and "CREATE VIEW" in s for s in sql.values())


def test_symbol_styles_use_a_temporary_view(base):
    """The view the text shows is created in the connection's temporary schema: the file is left as it is."""
    import sqlite3

    before = sqlite3.connect(base).execute("SELECT count(*) FROM sqlite_master").fetchone()
    v.validate(base, SNAPSHOT)
    assert sqlite3.connect(base).execute("SELECT count(*) FROM sqlite_master").fetchone() == before


def test_unique_uri_part_of_symbols(base):
    """/symbols part 2 (a part of its own, not a column bullet) is what makes `uri` unique."""
    results = v.validate(base, SNAPSHOT)
    assert result(results, "/req/geopackage-styling/symbols", 2, "unique values").outcome == "holds"
    assert v.text_tables(SNAPSHOT)["gpkgext_symbols"].columns["uri"].unique_part == 2


@pytest.mark.parametrize("sources, expected", [
    ({"type": "vector", "url": "u"}, "url"),
    ({"type": "vector", "url": "u", "geoDataClass": "g"}, "geoDataClass"),
    ({"type": "raster-dem", "geoDataClass": "g"}, "geoDataClass"),
    ({"type": "geojson", "data": "d", "geoDataClass": "g"}, "data"),  # the property is for tile and raster sources
    ({"type": "geojson", "data": "d"}, "data"),
    ({"type": "image", "url": "u"}, "url"),
    ({}, "url"),
])
def test_source_field(sources, expected):
    assert v.source_field(sources) == expected


def test_source_reference_in_a_style(tmp_path):
    """A source that names its GeoDataClass by `geoDataClass` is judged by that, not by its `url`."""
    path = build.build_case(build.CASES / "valid" / "geoDataClass-property.sql", tmp_path / "a.gpkg", SNAPSHOT)
    results = v.validate(path, SNAPSHOT)
    assert result(results, "/req/geopackage-styling/mapboxgl-style", 2).outcome == "holds"
    broken = build.build_case(build.CASES / "mapboxgl-style" / "geodataclass-not-annotated.sql", tmp_path / "b.gpkg",
                              SNAPSHOT)
    found = result(v.validate(broken, SNAPSHOT), "/req/geopackage-styling/mapboxgl-style", 2)
    assert found.outcome == "differs" and "`geoDataClass`" in found.evidence[0]


def test_source_layer_checks(tmp_path):
    req = "/req/geopackage-styling/mapboxgl-style"
    several = build.build_case(build.CASES / "valid" / "several-feature-types.sql", tmp_path / "a.gpkg", SNAPSHOT)
    results = v.validate(several, SNAPSHOT)
    assert (result(results, req, 3).outcome, result(results, req, 4).outcome) == ("holds", "holds")
    wrong = build.build_case(build.CASES / "mapboxgl-style" / "source-layer-not-a-feature-type.sql",
                             tmp_path / "b.gpkg", SNAPSHOT)
    found = result(v.validate(wrong, SNAPSHOT), req, 3)
    assert found.outcome == "differs" and "'roads'" in found.evidence[0] and "places" in found.evidence[0]
    open_ = build.build_case(build.CASES / "mapboxgl-style" / "several-feature-types-no-source-layer.sql",
                             tmp_path / "c.gpkg", SNAPSHOT)
    results = v.validate(open_, SNAPSHOT)
    assert result(results, req, 4).outcome == "not-checked"
    assert result(results, req, 3).outcome == "not-applicable"


def test_symbol_name_uniqueness_reports_the_style(tmp_path):
    path = build.build_case(build.CASES / "symbol-styles" / "duplicate-name-in-annotation.sql", tmp_path / "a.gpkg",
                            SNAPSHOT)
    found = result(v.validate(path, SNAPSHOT), "/req/geopackage-styling/symbol-styles", 5)
    assert found.outcome == "differs" and found.evidence == ["2 symbols named 'marker' for style 1"]
    path = build.build_case(build.CASES / "symbol-styles" / "duplicate-name-among-shared.sql", tmp_path / "b.gpkg",
                            SNAPSHOT)
    found = result(v.validate(path, SNAPSHOT), "/req/geopackage-styling/symbol-styles", 5)
    assert found.evidence == ["2 symbols named 'square' that have no Style annotation"]
