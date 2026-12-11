"""Tests for the examples (examples/*) and gpkg_portrayal.examples: the transcription builds, every rule in
example.toml applies to a result, and what counts as evidence stays what it is."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from gpkg_portrayal import build
from gpkg_portrayal import examples as ex
from gpkg_portrayal import validate as v
from gpkg_portrayal.spec_model import load_snapshot

SNAPSHOT = load_snapshot()
COMPUSULT = build.EXAMPLES / "24-010-compusult"


@pytest.fixture(scope="module")
def compusult(tmp_path_factory) -> Path:
    return build.build_example("24-010-compusult", tmp_path_factory.mktemp("example") / "compusult.gpkg", SNAPSHOT)


@pytest.fixture(scope="module")
def grouped(compusult) -> list[ex.Grouped]:
    meta = ex.load_example(COMPUSULT)
    out, unused = ex.group(v.validate(compusult, SNAPSHOT), meta["result"])
    assert not unused, f"rules that match no result: {unused}"
    return out


def test_example_toml_is_consistent():
    assert ex.problems(ex.load_example(COMPUSULT)) == []


def test_transcription(compusult):
    with closing(sqlite3.connect(compusult)) as conn:
        def count(sql: str) -> int:
            return conn.execute(sql).fetchone()[0]
        assert count("SELECT count(*) FROM gpkgext_styles") == 8  # B.13
        assert count("SELECT count(*) FROM gpkgext_stylesheets WHERE format = 'mbstyle'") == 8  # B.14
        assert count("SELECT count(*) FROM gpkgext_symbol_content") == 5  # B.16
        assert count("SELECT count(*) FROM gpkgext_symbols WHERE uri = symbol AND symbol = title") == 9  # B.18
        assert count("SELECT count(*) FROM gpkgext_fonts WHERE font IS NULL") == 10  # B.20
        assert count("SELECT count(*) FROM gpkgext_sa_reference") == 26  # B.23, the rows shown
        assert count("SELECT count(*) FROM gpkg_extensions WHERE extension_name = 'nsg_rbt'") == 13  # B.24
        assert count("SELECT count(*) FROM gpkg_extensions") == 13  # nothing registered besides B.24
        # B.19 row 1 agrees with the sprite metadata of B.17
        assert conn.execute("SELECT width, height, offset_x, offset_y FROM gpkgext_symbol_images WHERE id = 1"
                            ).fetchone() == (48, 76, 65, 0)
        # gpkg_sa_reference refers to imagery by rowid 4 (B.4 order)
        assert conn.execute("SELECT table_name FROM gpkg_contents WHERE rowid = 4").fetchone() == ("imagery",)


def test_evidence_that_differs(grouped):
    evidence = {(g.result.requirement, g.result.check) for g in grouped
                if not g.rests_on and g.result.outcome == "differs"}
    assert evidence == {
        ("/req/geopackage-styling/symbols", "`uri` is a URI"),
        ("GeoPackage 1.4 Req 17", "gdal validate_gpkg"),
        ("GeoPackage 1.4 Req 39", "gdal validate_gpkg"),
        ("GeoPackage 1.4 Req 43", "gdal validate_gpkg"),
    }


def test_results_on_placeholders_are_not_evidence(grouped):
    by_check = {(g.result.requirement, g.result.check): g for g in grouped}
    assert by_check[("/req/geopackage-styling/symbol-images", "sprites inside the sheet")].rests_on == ["sprite-sheets"]
    assert by_check[("/req/geopackage-styling/mapboxgl-style", "source refers to a GeoDataClass")].rule["question"] \
        == "stored-style-sheets"
    assert all(g.rests_on == ["ddl"] for g in grouped if g.result.check == "primary key")


def test_matches():
    result = v.Result("/req/x", 1, "check", "differs", "table_name = physical is …", ["row 1"])
    assert ex.matches({"requirement": "/req/x", "check": "check"}, result)
    assert ex.matches({"check": "check"}, result)  # any requirement
    assert not ex.matches({"requirement": "/req/y", "check": "check"}, result)
    assert ex.matches({"check": "check", "part": 1, "contains": "physical"}, result)
    assert ex.matches({"check": "check", "contains": "row 1"}, result)  # the evidence counts
    assert not ex.matches({"check": "check", "part": 2}, result)
    assert not ex.matches({"check": "check", "contains": "cultural"}, result)


def test_problems():
    meta = {"stand_in": [{"id": "a"}], "question": [{"id": "q"}],
            "result": [{"check": "c", "rests_on": ["a", "b"], "question": "r"}, {"requirement": "/req/x"}]}
    found = ex.problems(meta)
    assert any("no stand-in 'b'" in p for p in found)
    assert any("no question 'r'" in p for p in found)
    assert any("without a check" in p for p in found)


def test_render(compusult, grouped):
    page = ex.render(COMPUSULT, ex.load_example(COMPUSULT), SNAPSHOT, grouped)
    for heading in ("## In short", "## Evidence from the figures", "## Resting on a stand-in",
                    "## Questions for Compusult", "## Stand-ins", "## 24-010's requirement identifiers",
                    "## A second producer: Tech Maven's script, described", "## Reproduce"):
        assert heading in page
    assert "/req/rbt/fonts | /req/geopackage-styling/fonts" in page
    assert "*Would settle:* /req/geopackage-styling/symbol-images part 1, sprites inside the sheet." in page
    assert "conformance test" in page and "pass" not in page.lower().split()


def test_build_cli(tmp_path, capsys):
    out = tmp_path / "example.gpkg"
    assert build.main(["--example", "24-010-compusult", "--out", str(out)]) == 0
    assert out.is_file()
    assert build.example_path(COMPUSULT) == COMPUSULT / "examples.sql"
    with pytest.raises(SystemExit):
        build.main(["--example", "24-010-compusult", "--case", "cases/valid/base.sql"])
