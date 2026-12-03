"""Tests for gpkg_portrayal.describe, on the 24-010 example built from its transcription (the real GeoPackage
isn't in the repository)."""

from pathlib import Path

import pytest

from gpkg_portrayal import describe as d
from gpkg_portrayal.build import EXAMPLES, build_example
from gpkg_portrayal.examples import load_example
from gpkg_portrayal.spec_model import load_snapshot

FOLDER = EXAMPLES / "24-010-compusult"


@pytest.fixture(scope="module")
def text(tmp_path_factory) -> str:
    snapshot = load_snapshot()
    gpkg = build_example(FOLDER, tmp_path_factory.mktemp("describe") / "example.gpkg", snapshot)
    entry = {"gpkg": "work/example.gpkg", "out": "x.md", "intro": "Intro."}
    return d.section(entry, load_example(FOLDER), gpkg, snapshot)


def test_parts(text):
    assert text.startswith("Intro.\n\nWritten by `uv run python -m gpkg_portrayal.describe`")
    for heading in ("**Same run as the figures.**", "**Validator results.**", "`gpkgext_stylesheets`",
                    "`gpkgext_symbol_content`", "`gpkgext_fonts`", "**What it answers"):
        assert heading in text


def test_blocks_are_paragraphs_or_lists(text):
    # pages.md_blocks knows paragraphs and "- " lists only: a list may not follow a paragraph without a blank line.
    for block in text.strip().split("\n\n"):
        lines = block.splitlines()
        assert all(line.startswith("- ") for line in lines) or not any(line.startswith("- ") for line in lines)


def test_reads_the_placeholders(text):
    # The example's placeholders: a 1 x 1 PNG for each sprite sheet, a gzipped stub TrueType header for the fonts.
    assert "1 × 1 pixels" in text
    assert "TrueType, gzipped" in text
    assert "Question 1: Yes: it has all of them." in text


def test_short():
    assert d.short("abc") == "abc"
    long = "/users/x/" + "a" * 60 + "/RBT-TLM-3395.json"
    assert d.short(long) == "…/RBT-TLM-3395.json"
    assert d.short("x" * 100, 20) == "…" + "x" * 20


def test_rbt_europe_section_is_committed():
    meta = load_example(FOLDER)
    [entry] = meta["described"]
    assert [entry["out"]] == [name for _, name in meta["include"] if name == entry["out"]]
    text = (FOLDER / entry["out"]).read_text(encoding="utf-8")
    assert "26 of the 26 BLOBs" in text
    assert "520 × 321, 1019 × 524 pixels" in text


def test_missing_gpkg_is_skipped(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(d, "ROOT", tmp_path)
    assert d.main(["--check"]) == 0
    assert "skipped" in capsys.readouterr().out
