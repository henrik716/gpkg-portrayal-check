"""Tests for gpkg_portrayal.spec_examples: the annexes written into the documents from the 24-010 example."""

import pytest

from gpkg_portrayal import spec_examples as se
from gpkg_portrayal.build import EXAMPLES
from gpkg_portrayal.examples import load_example


@pytest.fixture(scope="module")
def annexes() -> dict[str, str]:
    return se.annexes("24-010-compusult")


def test_one_annex_per_document(annexes):
    assert set(annexes) == {"styling", "semantic-annotations"}
    for text in annexes.values():
        assert '[appendix,obligation="informative"]' in text
        assert "<<OGC24-010>>" in text


def test_every_table_under_its_anchor(annexes):
    for spec in load_example(EXAMPLES / "24-010-compusult")["spec_table"]:
        text = annexes[spec["document"]]
        assert f"[[{spec['anchor']}]]\n.`{spec['table']}`" in text
        assert f"Figure {spec['figure']}" in text


def test_blobs_are_described_not_placeholders(annexes):
    styling = annexes["styling"]
    assert "|1 |image/png |BLOB (PNG, 27690 bytes) |" in styling
    assert "|11 |NotoSansBold |BLOB (31551 bytes) |BLOB (zip, 21184053 bytes)" in styling
    assert "|1 |NGATopo_Cn_bld |_NULL_ |BLOB (zip, 117764 bytes)" in styling
    assert "PNG\r\n" not in styling and "PK" not in styling


def test_values_as_transcribed(annexes):
    styling, semantic = annexes["styling"], annexes["semantic-annotations"]
    assert "|2 |dot-8 |dot-8 |_NULL_ |dot-8" in styling  # B.18: uri is the symbol's name
    assert "|`+http://www.opengis.net/def/geodataclass/NSG/0/rbt-imagery+`" in semantic
    assert "Figure B.23, an excerpt" in semantic
    assert semantic.count("|gpkgext_vt_layers |id |") == 14


def test_intro(annexes):
    for text in annexes.values():
        assert "a GeoPackage of Releasable Basemap Tiles (RBT)" in text
        assert "the requirements of this document apply" in text
        assert "predate" not in text
    # Only 24-050's tables have BLOB columns.
    assert "A BLOB is described" in annexes["styling"]
    assert "A BLOB is described" not in annexes["semantic-annotations"]


def test_gpkg_contents(annexes):
    styling = annexes["styling"]
    assert "Figure B.4; two descriptions are cut off in the figure, marked …)" in styling
    assert "|`table_name` |`data_type` |`identifier` |`description` |`last_change` |`min_x` |" in styling
    assert "|hillshade3395 |tiles |hillshade |Hillshade generated with SRTM data courtesy of… |" in styling
    assert "|-20037508.342789244 |-19994875.533921562 |20037508.342789244 |19994875.53392155 |3395" in styling
    assert styling.index("[[compusult-gpkg_contents]]") < styling.index("[[compusult-gpkgext_styles]]")


def test_semantic_annotations_in_both(annexes):
    for document, styles in [("styling", "the styles of this document"), ("semantic-annotations", "the styles of OGC 24-050")]:
        text = annexes[document]
        assert "[[compusult-gpkgext_semantic_annotations]]" in text
        assert (f"to the vector tile layers of OGC 24-048 (`gpkgext_vt_layers`) and to {styles} (`gpkgext_styles`)."
                "\n\n[[compusult-gpkgext_sa_reference]]") in text


def test_cell():
    assert se.cell(None) == "_NULL_"
    assert se.cell(3) == "3"
    assert se.cell("a|b") == "a\\|b"
    assert se.cell("https://example.org/x") == "`+https://example.org/x+`"


def test_undescribed_blob():
    with pytest.raises(ValueError, match="doesn't describe"):
        se.blob_text({"blob": {}}, "gpkgext_fonts", "font", 1)


def test_check(tmp_path):
    (tmp_path / "spec" / "styling" / "sections").mkdir(parents=True)
    (tmp_path / "spec" / "semantic-annotations" / "sections").mkdir(parents=True)
    assert se.main(["--repo", str(tmp_path), "--check"]) == 1
    assert not (tmp_path / "spec" / "styling" / se.ANNEX).exists()
    assert se.main(["--repo", str(tmp_path)]) == 0
    assert se.main(["--repo", str(tmp_path), "--check"]) == 0
