"""Tests for gpkg_portrayal.pages: the pages in docs/, published with GitHub Pages."""

import re
import subprocess
from pathlib import Path

import pytest

from gpkg_portrayal import pages
from gpkg_portrayal.build import ROOT

SPEC_CLONE = ROOT.parent / "geopackage"
SPEC_LINK = re.compile(r'href="https://github\.com/opengeospatial/geopackage/blob/([0-9a-f]{40})/([^"#]+)#L(\d+)"')


@pytest.fixture(scope="module")
def data() -> pages.Data:
    return pages.gather()


@pytest.fixture(scope="module")
def rendered(data) -> dict[str, str]:
    return pages.render(data)


def test_docs_are_current(rendered):
    """docs/ holds what the module writes now. If this fails, run `uv run python -m gpkg_portrayal.pages`."""
    for name, text in rendered.items():
        path = pages.DOCS / name
        assert path.is_file(), f"{path} is missing"
        assert path.read_text(encoding="utf-8").replace("\r\n", "\n") == text, f"{path} is out of date"


def test_every_requirement_appears(data, rendered):
    index = rendered["requirements.html"]
    shown = [i for i, r in data.snapshot["requirements"].items() if r["kind"] in pages.SHOWN_KINDS]
    assert shown
    for ident in shown:
        assert f'id="{pages.slug(ident)}"' in index, ident
    assert index.count('class="req-row"') == len(shown)
    # In document order: the order of the snapshot.
    positions = [index.index(f'id="{pages.slug(i)}"') for i in shown]
    assert positions == sorted(positions)


def test_slugs_are_unique(data):
    idents = [i for i, r in data.snapshot["requirements"].items() if r["kind"] in pages.SHOWN_KINDS]
    assert len({pages.slug(i) for i in idents}) == len(idents)


def test_spec_links_point_to_existing_lines(data, rendered):
    links = set(SPEC_LINK.findall(rendered["requirements.html"]))
    assert links
    assert {sha for sha, _, _ in links} == {data.snapshot["commit_sha"]}
    if not (SPEC_CLONE / ".git").exists():
        pytest.skip("no clone of opengeospatial/geopackage next to this repository")
    lengths: dict[str, int] = {}
    for sha, file, line in sorted(links):
        if file not in lengths:
            shown = subprocess.run(["git", "-C", str(SPEC_CLONE), "show", f"{sha}:{file}"],
                                   check=False, capture_output=True, text=True, encoding="utf-8")
            if shown.returncode:
                pytest.skip(f"the clone doesn't have {sha[:7]}:{file}")
            lengths[file] = len(shown.stdout.splitlines())
        assert 1 <= int(line) <= lengths[file], f"{file}#L{line}"


def test_filters_match_the_data(data, rendered):
    index = rendered["requirements.html"]
    open_reqs = {f["requirement"] for f in data.findings if f.get("requirement") and f["status"] not in pages.SET_ASIDE}
    shown = [i for i, r in data.snapshot["requirements"].items() if r["kind"] in pages.SHOWN_KINDS]
    for ident in shown:
        row = re.search(rf'<tr class="req-row" id="{pages.slug(ident)}" data-findings="(\d)" data-example="(\d)"', index)
        assert row, ident
        assert row[1] == str(int(ident in open_reqs)), ident
        differs = any(g.result.requirement == ident and g.result.outcome == "differs" for g in data.example)
        assert row[2] == str(int(differs)), ident


def test_every_case_that_differs_is_linked(data, rendered):
    index = rendered["requirements.html"]
    shown = {i for i, r in data.snapshot["requirements"].items() if r["kind"] in pages.SHOWN_KINDS}
    linked = 0
    for case in data.cases:
        if any(r.outcome == "differs" and r.requirement in shown for r in case.results):
            assert f"/blob/main/{case.path}" in index, case.path
            linked += 1
    assert linked


def test_examples_page(data, rendered):
    page = rendered["examples.html"]
    for q in data.meta["question"]:
        assert pages.md(q["ask"]) in page
    for s in data.meta["stand_in"]:
        assert f"<code>{s['id']}</code>" in page
    for m in data.meta["mapping"]:
        assert f"<tr><td><code>{pages.esc(m['rbt'])}</code></td>" in page, m["rbt"]
    assert "A second producer: Tech Maven" in page


def test_no_test_suite_wording(rendered):
    """The pages check against a draft: no pass/FAIL, and "conformance" only to say it isn't a conformance test.

    The findings quote the spec, which has a conformance clause, so "conformance" is checked in the module's own
    strings rather than in the pages.
    """
    for text in rendered.values():
        assert not re.search(r"\b(pass|passes|passed|fail|fails|failed|PASS|FAIL)\b", text)
    source = Path(pages.__file__).read_text(encoding="utf-8")
    assert source.count("conformance") == source.count("not a conformance test") > 0


def test_markdown_inline():
    assert pages.md("a `<b>` [c](https://x.org/?a=1&b=2) **d** *e* 2*3") == (
        'a <code>&lt;b&gt;</code> <a href="https://x.org/?a=1&amp;b=2">c</a> <strong>d</strong> <em>e</em> 2*3')
    assert pages.md_blocks("p one\nstill one\n\n- a\n- `b`") == (
        "<p>p one still one</p>\n<ul><li>a</li><li><code>b</code></li></ul>")


def test_asciidoc_inline():
    assert pages.adoc("the `font` (https://example.org/f[the API]) <x>") == (
        'the <code>font</code> (<a href="https://example.org/f">the API</a>) &lt;x&gt;')


def test_no_build_date(rendered):
    for text in rendered.values():
        assert not re.search(r"20\d\d-\d\d-\d\dT|generated on|built on", text, re.IGNORECASE)
