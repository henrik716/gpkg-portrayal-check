"""Tests for gpkg_portrayal.findings: on the fixture document, and on small documents written by each test."""

import json
from pathlib import Path

import pytest

import extract_requirements as er
from gpkg_portrayal import findings as fd

FIXTURE = Path(__file__).parent / "fixtures" / "geopackage"
GIT = {"branch": "main", "commit": "abc1234", "commit_sha": "abc1234" + "0" * 33, "uncommitted_changes": False}


def snapshot_of(repo: Path, specs: list[str]) -> dict:
    return {**GIT, **er.extract(repo, specs)}


def requirement(ident: str, table: str | None = None, bullets: tuple[str, ...] = (), sql: str | None = None,
                description: str | None = None, text: str = "Rows SHALL be kept.") -> str:
    """A requirement block in the style of 24-050, optionally listing columns and followed by example SQL."""
    part = f"Rows SHALL be in a `{table}` table containing the following columns:" if table else text
    lines = ["[requirement]", "====", "[%metadata]", f"identifier:: {ident}",
             f"description:: {description or 'For ' + ident}", f"part:: {part}", *(f"* {b}" for b in bullets),
             "====", ""]
    if sql:
        lines += ["[source,sql]", "----", sql.strip(), "----", ""]
    return "\n".join(lines)


def spec_of(tmp_path: Path, *blocks: str) -> dict:
    """Write a one-file document under tmp_path/spec/t and extract it."""
    spec = tmp_path / "spec" / "t"
    (spec / "sections").mkdir(parents=True)
    (spec / "00-000.adoc").write_text("= Test\n:docnumber: 00-000\n\ninclude::sections/06.adoc[]\n", encoding="utf-8")
    (spec / "sections" / "06.adoc").write_text("== Test\n\n" + "\n".join(blocks), encoding="utf-8")
    return snapshot_of(tmp_path, ["t"])


def by_id(findings: list[fd.Finding]) -> dict[str, fd.Finding]:
    return {f.id: f for f in findings}


def test_fixture_document():
    found = by_id(fd.automatic_findings(snapshot_of(FIXTURE, ["demo"])))
    assert set(found) == {
        "columns/gpkgext_things/title",
        "columns/gpkgext_things/uri",
        "nullable/gpkgext_thing_parts/name",
        "example-sql:/req/demo/thing-parts:2",
        "reference:/req/demo/annotations",
        "reference:https://www.opengis.net/spec/geopackage-demo/1.0/req/core",
        "abstract-test:/req/demo/thing-parts",
        "abstract-test:/req/demo/extension-declaration",
    }
    title = found["columns/gpkgext_things/title"]
    assert (title.category, title.requirement, title.file, title.lines) == (
        "contradiction", "/req/demo/things", "spec/demo/sections/06-demo.adoc", [9])
    assert title.evidence == ["SQL: `title TEXT NOT NULL`"]
    assert found["example-sql:/req/demo/thing-parts:2"].category == "editorial"


def test_column_checks(tmp_path):
    snapshot = spec_of(tmp_path, requirement(
        "/req/t/one", "t1",
        ("`id`, a primary key", "`a`, an optional value", "`b`, a foreign key to `other`",
         "`c`, the content as a BLOB", "`d`, a name that is unique", "`e`, a value", "`f`, listed but not created"),
        "CREATE TABLE t1 (id INTEGER PRIMARY KEY, a TEXT NOT NULL, b INTEGER REFERENCES wrong, c TEXT, d TEXT,"
        " e TEXT NOT NULL, g TEXT)"))
    found = by_id(fd.automatic_findings(snapshot))
    table_findings = {i: f.category for i, f in found.items() if "/t1/" in i}
    assert table_findings == {
        "columns/t1/g": "contradiction",
        "columns/t1/f": "contradiction",
        "notnull/t1/a": "contradiction",
        "foreign-key/t1/b": "contradiction",
        "nullable/t1/b": "unstated",
        "type/t1/c": "contradiction",
        "nullable/t1/c": "unstated",
        "unique/t1/d": "contradiction",
        "nullable/t1/d": "unstated",
    }
    assert found["foreign-key/t1/b"].summary == (
        "For `t1.b` the text gives a foreign key to `other`, the example SQL a foreign key to `wrong`.")
    assert found["notnull/t1/a"].evidence == ["Text: `a`, an optional value", "SQL: `a TEXT NOT NULL`"]


def test_unstated_unique_and_consistency(tmp_path):
    snapshot = spec_of(
        tmp_path,
        requirement("/req/t/one", "t1", ("`id`, a primary key", "`uri`, a URI"),
                    "CREATE TABLE t1 (\n  id INTEGER PRIMARY KEY AUTOINCREMENT,\n  uri TEXT NOT NULL,\n  UNIQUE(uri)\n)"),
        requirement("/req/t/two", "t2", ("`id`, a primary key", "`uri`, a URI"),
                    "CREATE TABLE t2 (\n  id INTEGER PRIMARY KEY,\n  uri TEXT NOT NULL\n)"))
    found = by_id(fd.automatic_findings(snapshot))
    assert found["unique/t1/uri"].category == "unstated"
    assert found["unique/t1/uri"].evidence == ["SQL: `UNIQUE(uri)`"]
    assert found["consistency/t/uri"].evidence == ["`t1`: `uri TEXT NOT NULL` (UNIQUE)", "`t2`: `uri TEXT NOT NULL`"]
    assert found["consistency/t/autoincrement"].evidence == [
        "`t1`: `id INTEGER PRIMARY KEY AUTOINCREMENT`", "`t2`: `id INTEGER PRIMARY KEY`"]
    assert not any(i.startswith("nullable/") for i in found)


def test_missing_and_editorial(tmp_path):
    snapshot = spec_of(
        tmp_path,
        requirement("/req/t/no-sql", "t1", ("`id`, a primary key",), description="For defining things"),
        requirement("/req/t/no-columns", sql="CREATE TABLE t2 (id INTEGER PRIMARY KEY)",
                    description="For defining things"))
    found = by_id(fd.automatic_findings(snapshot))
    assert {i: f.category for i, f in found.items()} == {
        "example/t1": "missing",
        "table/t2": "missing",
        "description/t/for-defining-things": "editorial",
        "extension-declaration/t": "missing",
        "abstract-test:/req/t/no-sql": "missing",
        "abstract-test:/req/t/no-columns": "missing",
    }
    assert found["extension-declaration/t"].requirement is None


def test_extension_declaration_found(tmp_path):
    snapshot = spec_of(tmp_path, requirement(
        "/req/t/extensions", text="The GeoPackage SHALL include rows in the table `gpkg_extensions`."))
    assert "extension-declaration/t" not in by_id(fd.automatic_findings(snapshot))


NOTES = """
[[reading]]
id = "reading/found"
category = "editorial"
document = "demo"
requirement = "/req/demo/things"
file = "spec/demo/sections/06-demo.adoc"
quote = "Things SHALL be defined"
summary = "A finding from reading."

[[reading]]
id = "reading/gone"
category = "missing"
document = "demo"
file = "spec/demo/sections/06-demo.adoc"
quote = "text that is no longer there"
summary = "A finding whose text changed."

[[note]]
finding = "reading/found"
status = "intended"
comment = "Meant that way."
by = "Henrik"
where = "a meeting"

[[note]]
finding = "columns/gpkgext_things/title"
comment = "Asked about."
by = "Jérôme St-Louis"

[[note]]
finding = "columns/gpkgext_things/gone"
comment = "About a finding that no longer appears."
by = "Henrik"
"""


def test_reading_and_notes(tmp_path):
    notes = tmp_path / "notes.toml"
    notes.write_text(NOTES, encoding="utf-8")
    snapshot = snapshot_of(FIXTURE, ["demo"])
    findings, stale = fd.collect(snapshot, notes, FIXTURE)
    found = by_id(findings)

    assert (found["reading/found"].lines, found["reading/found"].quote_found) == ([11], True)
    assert found["reading/found"].status == "intended"
    assert found["reading/gone"].quote_found is False
    assert found["columns/gpkgext_things/title"].note["by"] == "Jérôme St-Louis"
    assert found["columns/gpkgext_things/title"].status == "open"
    assert [n["finding"] for n in stale] == ["columns/gpkgext_things/gone"]
    # Under /req/demo/things the contradictions come before the editorial finding from reading.
    things = [f.id for f in findings if f.requirement == "/req/demo/things"]
    assert things == ["columns/gpkgext_things/title", "columns/gpkgext_things/uri", "reading/found"]

    md = fd.render_markdown(snapshot, findings, stale)
    open_part, aside_part = md.split("## Set aside")
    assert "reading/found" not in open_part and "reading/found" in aside_part
    assert "Note (intended; Henrik, a meeting): Meant that way." in aside_part
    assert "Note (Jérôme St-Louis): Asked about." in open_part
    assert "## Text changed since noted" in md and "reading/gone" in md.split("## Text changed since noted")[1]
    assert "## Notes on findings that no longer appear" in md
    assert "06-demo.adoc:11](https://github.com/opengeospatial/geopackage/blob/abc1234" in md


@pytest.mark.parametrize(("notes", "message"), [
    ('[[note]]\nfinding = "x"\nstatus = "done"\n', "status must be one of"),
    ('[[note]]\ncomment = "no finding"\n', "without `finding`"),
    ('[[reading]]\nid = "r"\ncategory = "typo"\ndocument = "demo"\nfile = "f"\nquote = "q"\nsummary = "s"\n',
     "category must be one of"),
    ('[[reading]]\nid = "r"\ncategory = "editorial"\n', "lacks document, file, quote, summary"),
])
def test_notes_are_checked(tmp_path, notes, message):
    path = tmp_path / "notes.toml"
    path.write_text(notes, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        fd.collect(snapshot_of(FIXTURE, ["demo"]), path, FIXTURE)


def test_main_writes_report_and_json(tmp_path, capsys):
    snapshot_path = tmp_path / "requirements.json"
    snapshot_path.write_text(json.dumps(snapshot_of(FIXTURE, ["demo"])), encoding="utf-8")
    report, out = tmp_path / "reports" / "findings.md", tmp_path / "findings.json"
    fd.main(["--repo", str(FIXTURE), "--snapshot", str(snapshot_path), "--notes", str(tmp_path / "none.toml"),
             "--report", str(report), "--json", str(out)])
    assert report.read_text(encoding="utf-8").startswith("# Findings on the text of OGC 99-999")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data["findings"]) == 8 and data["stale_notes"] == []
    assert data["findings"][0]["status"] == "open"
    assert "8 open" in capsys.readouterr().out
