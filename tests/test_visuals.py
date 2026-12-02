"""Tests for gpkg_portrayal.visuals: the figures on the pages."""

import re
from collections import Counter

import pytest

from gpkg_portrayal import pages, visuals
from gpkg_portrayal.spec_model import load_snapshot, text_tables


@pytest.fixture(scope="module")
def snapshot() -> dict:
    return load_snapshot()


@pytest.fixture(scope="module")
def data() -> pages.Data:
    return pages.gather()


def test_diagram_has_every_table_and_reference(snapshot):
    svg, note = visuals.table_diagram(snapshot, Counter({"/req/geopackage-styling/styles": 2}), pages.slug)
    tables = text_tables(snapshot)
    for name, t in tables.items():
        assert f">{name}</text>" in svg
        assert f'href="#{pages.slug(t.requirement)}"' in svg
    foreign_keys = sum(1 for t in tables.values() for c in t.columns.values() if c.foreign_key)
    assert svg.count('<line class="edge" ') == foreign_keys == 4
    assert svg.count('<line class="edge loose" ') == 3
    assert "…/styles · 2 open findings" in svg
    assert "…/fonts · 0 open findings" in svg
    assert "<code>gpkgext_symbols.title</code>" in note


def test_diagram_refuses_an_unplaced_table(snapshot, monkeypatch):
    monkeypatch.delitem(visuals.PLACE, "gpkgext_fonts")
    with pytest.raises(ValueError, match="gpkgext_fonts"):
        visuals.table_diagram(snapshot, Counter(), pages.slug)


def test_category_bar():
    html = visuals.category_bar(Counter({"missing": 3, "editorial": 1}))
    widths = [float(w) for w in re.findall(r"width:([\d.]+)%", html)]
    assert widths == [75.0, 25.0]
    assert "missing <b>3</b>" in html and "contradiction <b>0</b>" in html  # every category in the legend


def test_outcome_bars_share_one_scale():
    html = visuals.outcome_bars([("a", Counter(holds=30, differs=10)), ("b", Counter(holds=10))])
    assert 'class="stack" style="width:100.00%"' in html
    assert 'class="stack" style="width:25.00%"' in html
    assert "30 holds · 10 differs" in html


def test_outcomes_are_never_green():
    for colours in (visuals.LIGHT, visuals.DARK):
        greens = {colours["cat-editorial"], "#008a17", "#0aac23"}
        assert not {v for k, v in colours.items() if k.startswith("o-")} & greens


def test_glance_table():
    html = visuals.glance_table([{
        "ident": "/req/x", "slug": "req-x", "checks": 2, "cases": 1,
        "findings": [("missing", "m/1", "a"), ("contradiction", "c/1", "b")],
        "results": [("differs", "check", True), ("holds", "other", False)]}])
    assert html.index("var(--cat-contradiction)") < html.index("var(--cat-missing)")  # by category order
    assert "2 (1 on stand-ins)" in html
    assert 'class="dot stand-in" style="border-color:var(--o-differs)"' in html


def test_sa_network(data):
    svg = visuals.sa_network(data.rows)
    style_rows = [r for r in data.rows["sa_reference"] if r[0] == "gpkgext_styles"]
    assert svg.count('<path class="link" data-a="s') == len(style_rows)
    assert "gpkgext_vt_layers id 43–56 (14 rows)" in svg
    assert "gpkg_contents: imagery" in svg
    linked = {r[2] for r in style_rows}
    assert svg.count('class="node idle"') == len({s for s, _ in data.rows["styles"]} - linked)


def test_sprite_layout(data):
    svg, table, sheets = visuals.sprite_layout(data.rows)
    assert svg.count('<rect class="sprite"') == len(data.rows["symbol_images"]) == 9
    assert "9: circle-dot-8, 8 × 8 px at (512, 309)" in svg
    assert sheets.startswith("All 9 are in one sheet: content_id 1,")
    assert table.count("<tr>") == 10
