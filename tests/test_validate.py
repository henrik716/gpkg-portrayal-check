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
