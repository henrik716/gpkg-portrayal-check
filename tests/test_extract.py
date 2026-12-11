"""Tests for tools/extract_requirements.py, on the fixture document in tests/fixtures/geopackage/spec/demo."""

from pathlib import Path

import pytest

import extract_requirements as er

REPO = Path(__file__).parent / "fixtures" / "geopackage"


@pytest.fixture(scope="module")
def snapshot() -> dict:
    return er.extract(REPO, ["demo"])


@pytest.fixture(scope="module")
def reqs(snapshot) -> dict:
    return snapshot["requirements"]


def test_document_info_follows_uncommented_includes(snapshot):
    info = snapshot["documents"]["demo"]
    assert info["docnumber"] == "99-999"
    assert info["title"] == "GeoPackage Extension for Demonstration"
    assert info["edition"] == "0.9.0"
    assert info["external_id"] == "https://www.opengis.net/is/geopackage-demo/1.0"
    assert info["files"] == ["spec/demo/sections/06-demo.adoc", "spec/demo/sections/aa-ats.adoc"]


def test_only_included_uncommented_blocks(reqs):
    assert list(reqs) == [
        "/req/demo/things",
        "/rec/demo/thing-uris",
        "/req/demo/thing-parts",
        "/req/demo/extension-declaration",
        "https://www.opengis.net/geopackage-demo/req",
        "https://www.opengis.net/spec/geopackage-demo/1.0/conf/core",
        "/conf/demo/things",
    ]
    assert [r["kind"] for r in reqs.values()] == [
        "requirement", "recommendation", "requirement", "requirement", "requirements-class", "conformance-class",
        "abstract-test"]


def test_label_as_identifier(reqs):
    rc = reqs["https://www.opengis.net/geopackage-demo/req"]
    assert rc["identifier_key"] == "label"
    assert rc["metadata"]["inherit"] == ["http://www.geopackage.org/spec140/#extension_mechanism"]
    assert "identifier_key" not in reqs["/req/demo/things"]


def test_location_and_section(reqs):
    things = reqs["/req/demo/things"]
    assert (things["file"], things["line"], things["section"]) == ("spec/demo/sections/06-demo.adoc", 9, "Things")
    assert things["description"] == "For defining things"
    assert reqs["/req/demo/extension-declaration"]["section"] == "Declaring use of the extension"


def test_columns_from_bullets(reqs):
    (part,) = reqs["/req/demo/things"]["parts"]
    assert part["table"] == "gpkgext_things"
    assert [c["names"] for c in part["columns"]] == [["id"], ["thing"], ["width", "height"]]
    assert part["columns"][2]["text"] == "optional dimensions that may continue on the next line"


def test_part_continuation_line_is_prose(reqs):
    parts = reqs["/rec/demo/thing-uris"]["parts"]
    assert len(parts) == 2
    assert parts[1]["text"].endswith("`demo::[thing]` (`[thing]` is the name of the thing)")
    assert "columns" not in parts[1]


def test_example_sql_is_run(reqs):
    (example,) = reqs["/req/demo/things"]["examples"]
    assert example["title"] == "Example SQL statement for creating the `gpkgext_things` table"
    assert example["runs"] is True
    table = example["tables"]["gpkgext_things"]
    columns = {c["name"]: c for c in table["columns"]}
    assert list(columns) == ["id", "thing", "title", "width", "height", "uri"]
    assert columns["title"]["notnull"] and not columns["uri"]["notnull"]
    assert columns["id"]["pk"] == 1
    assert table["unique"] == [["uri"]]


def test_examples_follow_the_last_requirement_until_a_heading(reqs):
    examples = reqs["/req/demo/thing-parts"]["examples"]
    assert [e["runs"] for e in examples] == [True, False]
    assert examples[0]["title"] is None
    parts_table = examples[0]["tables"]["gpkgext_thing_parts"]
    assert parts_table["foreign_keys"] == [{"column": "thing_id", "table": "gpkgext_things", "to": None}]
    assert parts_table["unique"] == [["thing_id", "name"]]
    assert "error" in examples[1]
    assert reqs["/req/demo/extension-declaration"]["examples"] == []


def test_open_block_part_keeps_its_table(reqs):
    (part,) = reqs["/req/demo/extension-declaration"]["parts"]
    assert part["text"].startswith("The GeoPackage SHALL include the following rows")
    assert "|`gpkgext_things`  |`demo_things`" in part["text"]


def test_metadata_of_tests(reqs):
    test = reqs["/conf/demo/things"]
    assert test["metadata"]["target"] == ["/req/demo/things"]
    method = test["metadata"]["test-method"][0]
    assert method.startswith("*Given:* a GeoPackage +")
    assert method.endswith("- assert that the table has the columns of `/req/demo/things`")


def test_references_and_undefined_ones(snapshot, reqs):
    assert reqs["/req/demo/thing-parts"]["references"] == ["/req/demo/annotations", "/req/demo/things"]
    assert reqs["https://www.opengis.net/spec/geopackage-demo/1.0/conf/core"]["references"] == [
        "https://www.opengis.net/spec/geopackage-demo/1.0/req/core", "/conf/demo/things"]
    assert snapshot["undefined_references"] == {
        "/req/demo/annotations": ["/req/demo/thing-parts"],
        "https://www.opengis.net/spec/geopackage-demo/1.0/req/core": [
            "https://www.opengis.net/spec/geopackage-demo/1.0/conf/core"],
    }
    assert snapshot["duplicate_identifiers"] == []


@pytest.mark.parametrize(("item", "names", "text"), [
    ("`id`, a primary key", ["id"], "a primary key"),
    ("`offset_x`, `offset_y`, `pixel_ratio`, optional parameters", ["offset_x", "offset_y", "pixel_ratio"],
     "optional parameters"),
    ("no column here", [], "no column here"),
])
def test_column_names(item, names, text):
    assert er.column_names(item) == (names, text)


def test_undefined_xrefs(tmp_path):
    (tmp_path / "a.adoc").write_text(
        "[[table-a]]\n.A table\n\nSee <<table-a>> and <<table-b,the other one>> and <<OGC24-010>>.\n"
        "// See <<commented-out>>\n", encoding="utf-8")
    (tmp_path / "b.adoc").write_text("* [[[OGC24-010,OGC 24-010]]],\nAlso <<missing>>.\n", encoding="utf-8")
    found = er.undefined_xrefs(tmp_path, [tmp_path / "a.adoc", tmp_path / "b.adoc"])
    assert found == {"table-b": ["a.adoc:4"], "missing": ["b.adoc:2"]}


def test_fixture_xrefs_resolve(snapshot):
    assert snapshot["documents"]["demo"]["undefined_xrefs"] == {}


def test_queries_that_need_other_examples_tables_run_in_context():
    requirements = {"/req/a": {"examples": [
        {"runs": False, "error": "no such table: t", "sql": "SELECT * FROM t WHERE x = :x"},
        {"runs": True, "tables": {"t": {}}, "sql": "CREATE TABLE t (x)"},
        {"runs": False, "error": "near \"SELEKT\": syntax error", "sql": "SELEKT"}]}}
    er.retry_in_context(requirements)
    first, _, last = requirements["/req/a"]["examples"]
    assert first["runs"] is True and first["in_context"] is True and "error" not in first
    assert last["runs"] is False
