"""Tests for gpkg_portrayal.spec_examples: the example tables written into the documents from the 24-010 example."""

import pytest

from gpkg_portrayal import spec_examples as se
from gpkg_portrayal.build import EXAMPLES
from gpkg_portrayal.examples import load_example


@pytest.fixture(scope="module")
def files() -> dict[str, str]:
    return se.examples("24-010-compusult")


def styling(files, table: str) -> str:
    return files[f"styling/sections/examples/{table}.adoc"]


def test_one_file_per_table(files):
    specs = load_example(EXAMPLES / "24-010-compusult")["spec_table"]
    assert set(files) == {f"{s['document']}/sections/examples/{s['table']}.adoc" for s in specs}
    assert "semantic-annotations/sections/examples/gpkgext_sa_reference.adoc" in files
    for text in files.values():
        assert text.startswith("// Generated from examples/24-010-compusult in henrik716/gpkg-portrayal-check")
        assert "[appendix" not in text and "== " not in text  # a table, not an annex or a section


def test_every_table_under_its_anchor(files):
    for spec in load_example(EXAMPLES / "24-010-compusult")["spec_table"]:
        text = files[f"{spec['document']}/sections/examples/{spec['table']}.adoc"]
        assert f"[[{spec['anchor']}]]\n.`{spec['table']}` of an RBT GeoPackage produced by Compusult" in text
        adapted = "adapted from " if spec.get("adapted") else ""
        assert f"({adapted}<<OGC24-010>>, Figure {spec['figure']}" in text


def test_blobs_are_described_not_placeholders(files):
    assert "|1 |image/png |BLOB (PNG, 27690 bytes) |" in styling(files, "gpkgext_symbol_content")
    fonts = styling(files, "gpkgext_fonts")
    assert "|1 |NGATopo_Cn_bld |_NULL_ |BLOB (zip, 117764 bytes)" in fonts
    for text in files.values():
        assert "PNG\r\n" not in text and "PK" not in text


def test_fonts_replaced_by_noto_sans(files):
    fonts = styling(files, "gpkgext_fonts")
    assert "|11 |NotoSansBold |BLOB (TrueType, 631484 bytes) |BLOB (zip, 21184053 bytes)" in fonts
    assert "|13 |NotoSansRegular |BLOB (TrueType, 621572 bytes) |" in fonts
    assert "Figure B.20; the `font` BLOBs of rows 11 to 13 are the TrueType files of Noto Sans 2.015" in fonts
    assert "31551" not in fonts and "HTML" not in fonts and "gzip" not in fonts


def test_values_as_transcribed(files):
    semantic = files["semantic-annotations/sections/examples/gpkgext_semantic_annotations.adoc"]
    sa = files["semantic-annotations/sections/examples/gpkgext_sa_reference.adoc"]
    assert "Figure B.23, an excerpt" in sa
    assert "(<<OGC24-010>>, Figure B.19, an excerpt)" in styling(files, "gpkgext_symbol_images")
    assert sa.count("|gpkgext_vt_layers |id |") == 14


def test_geodataclass_uris_are_https(files):
    for document in ("styling", "semantic-annotations"):
        text = files[f"{document}/sections/examples/gpkgext_semantic_annotations.adoc"]
        assert "|`+https://www.opengis.net/def/geodataclass/NSG/0/rbt-imagery+`" in text
        assert "|`+http://" not in text
        assert "Figure B.22; the URIs begin with `https://` where the figure has `http://`)" in text
        assert '[cols="1,3,2,12,11",options="header"]' in text  # room for GeoDataClass


def test_adapted_to_the_recommendations(files):
    """Jérôme on #697 (2026-12-09): the examples show what 24-050 recommends, not what the pilot did."""
    symbols = styling(files, "gpkgext_symbols")
    assert "(adapted from <<OGC24-010>>, Figure B.18, an excerpt; the figure repeats each symbol's name in `uri`, which is NULL here)" in symbols
    assert "|2 |dot-8 |dot-8 |_NULL_ |_NULL_" in symbols  # B.18 has the symbol's name in uri
    content = styling(files, "gpkgext_symbol_content")
    assert "(adapted from <<OGC24-010>>, Figure B.16; each `uri` is the `sprite` URL of the figure followed by `.png`)" in content
    assert "|3 |image/png |BLOB (PNG, 137121 bytes) |`+https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-3395/sprite.png+`" in content
    assert "sprite+`" not in content


def test_adapt():
    spec = {"null": ["b"], "suffix": {"c": ".png"}, "prefix": {"http://": "https://"}}
    assert se.adapt("b", "x", spec) is None
    assert se.adapt("c", "http://a/sprite", spec) == "https://a/sprite.png"
    assert se.adapt("c", None, spec) is None
    assert se.adapt("a", "http://a", spec) == "https://a"
    assert se.adapt("a", 3, {}) == 3


def test_rewrite():
    prefixes = {"http://a/": "https://a/"}
    assert se.rewrite("http://a/x", prefixes) == "https://a/x"
    assert se.rewrite("http://b/x", prefixes) == "http://b/x"
    assert se.rewrite(3, prefixes) == 3
    assert se.rewrite("http://a/x", {}) == "http://a/x"


def test_no_disclaimer(files):
    for text in files.values():
        assert "requirements of this document apply" not in text
        assert "annex" not in text


def test_gpkg_contents(files):
    """Split in two tables, so the bounds fit the page."""
    text = styling(files, "gpkg_contents")
    assert "Figure B.4; two descriptions are cut off in the figure, marked …)" in text
    assert "|`table_name` |`data_type` |`identifier` |`description` |`last_change`\n" in text
    assert "|hillshade3395 |tiles |hillshade |Hillshade generated with SRTM data courtesy of… |2024-03-26T17:26:48.730Z\n" in text
    assert ("\n[[compusult-gpkg_contents-2]]\n.`gpkg_contents` of an RBT GeoPackage produced by Compusult, continued: "
            "the bounding box and spatial reference system of each table (<<OGC24-010>>, Figure B.4)\n") in text
    assert "|`table_name` |`min_x` |`min_y` |`max_x` |`max_y` |`srs_id`\n" in text
    assert "|physical |-20037508.342789244 |-19994875.533921562 |20037508.342789244 |19994875.53392155 |3395" in text
    assert text.count("|===") == 4


def test_parts_show_exactly_the_columns():
    spec = {"table": "t", "columns": ["a", "b", "c"], "parts": [["a", "b"], ["a", "c"]], "continued": ["x"]}
    assert se.parts(spec) == [["a", "b"], ["a", "c"]]
    assert se.parts({"table": "t", "columns": ["a", "b"]}) == [["a", "b"]]
    with pytest.raises(ValueError, match="exactly its columns"):
        se.parts({**spec, "parts": [["a", "b"]], "continued": []})
    with pytest.raises(ValueError, match="one continued line"):
        se.parts({**spec, "continued": []})


def test_sa_reference_about(files):
    for document, styles in [("styling", "the styles of this document"), ("semantic-annotations", "the styles of OGC 24-050")]:
        text = files[f"{document}/sections/examples/gpkgext_sa_reference.adoc"]
        assert (f"to the vector tile layers of OGC 24-048 (`gpkgext_vt_layers`) and to {styles} (`gpkgext_styles`)."
                " All four semantic annotations are of the `GeoDataClass` type (<<compusult-gpkgext_semantic_annotations>>),"
                " so the `gpkgext_styles` rows say which GeoDataClasses each style portrays."
                "\n\n[[compusult-gpkgext_sa_reference]]") in text


def test_cell():
    assert se.cell(None) == "_NULL_"
    assert se.cell(3) == "3"
    assert se.cell("a|b") == "a\\|b"
    assert se.cell("https://example.org/x") == "`+https://example.org/x+`"


def test_blob_text():
    meta = {"blob": {"t.c": {"kind": "", "sizes": {"1": 10, "2": 20}}}}
    assert se.blob_text(meta, "t", "c", 1) == "BLOB (10 bytes)"
    replaced = {"c": {"kind": "TrueType", "sizes": {"1": 99}}}
    assert se.blob_text(meta, "t", "c", 1, replaced) == "BLOB (TrueType, 99 bytes)"
    assert se.blob_text(meta, "t", "c", 2, replaced) == "BLOB (20 bytes)"  # a row the replacement doesn't cover
    with pytest.raises(ValueError, match="doesn't describe"):
        se.blob_text({"blob": {}}, "gpkgext_fonts", "font", 1)


def test_check(tmp_path):
    assert se.main(["--repo", str(tmp_path), "--check"]) == 1
    assert not (tmp_path / "spec" / "styling" / se.FOLDER).exists()
    assert se.main(["--repo", str(tmp_path)]) == 0
    assert (tmp_path / "spec" / "styling" / se.FOLDER / "gpkgext_fonts.adoc").is_file()
    assert se.main(["--repo", str(tmp_path), "--check"]) == 0
