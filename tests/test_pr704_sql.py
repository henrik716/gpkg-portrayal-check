"""Run the SQL of opengeospatial/geopackage#704 in SQLite.

The SQL blocks are read from the AsciiDoc at the PR's commit in the clone of
opengeospatial/geopackage next to this repository, so the test checks the text
as written: the table definitions, the `style_symbols` view, the symbol lookup
query and the uniqueness check of /req/geopackage-styling/symbol-styles.
When #704 merges, point SPEC_REF at the merge commit.
"""

import re
import sqlite3
import subprocess

import pytest

from gpkg_portrayal.build import ROOT

SPEC_CLONE = ROOT.parent / "geopackage"
SPEC_REF = "fdbfe1b0c2db5537484e0c4ebd17c0be85d2440c"  # #704, branch symbol-uris-optional
STYLING = "spec/styling/sections/06-styling.adoc"
SEMANTIC = "spec/semantic-annotations/sections/06-semantic-annotations.adoc"
SQL_BLOCK = re.compile(r"\[source,sql\]\n----\n(.*?)\n----", re.DOTALL)


def _blocks(path: str) -> list[str]:
    if not (SPEC_CLONE / ".git").exists():
        pytest.skip("no clone of opengeospatial/geopackage next to this repository")
    shown = subprocess.run(["git", "-C", str(SPEC_CLONE), "show", f"{SPEC_REF}:{path}"],
                           check=False, capture_output=True, text=True, encoding="utf-8")
    if shown.returncode:
        pytest.skip(f"the clone doesn't have {SPEC_REF[:7]}:{path}")
    return SQL_BLOCK.findall(shown.stdout)


@pytest.fixture(scope="module")
def sql() -> dict:
    styling = _blocks(STYLING)
    return {
        "ddl": _blocks(SEMANTIC) + [b for b in styling if b.lstrip().upper().startswith("CREATE")],
        "lookup": next(b for b in styling if ":style_id" in b),
        "check": next(b for b in styling if "HAVING" in b),
    }


def _fresh(sql) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    for block in sql["ddl"]:
        db.executescript(block if block.rstrip().endswith(";") else block + ";")
    return db


@pytest.fixture
def model(sql) -> sqlite3.Connection:
    """Styles day (1) and night (2) with Style annotations 10 and 20, plain (3) without.

    Shared symbols: harbour (100), light (101, with only a GeoDataClass annotation).
    Day has its own harbour (200), night its own buoy (300).
    """
    db = _fresh(sql)
    db.executescript("""
        INSERT INTO gpkgext_styles(id, style) VALUES (1, 'day'), (2, 'night'), (3, 'plain');
        INSERT INTO gpkgext_semantic_annotations(id, type, title)
            VALUES (10, 'Style', 'day'), (20, 'Style', 'night'), (99, 'GeoDataClass', 'topo');
        INSERT INTO gpkgext_sa_reference VALUES
            ('gpkgext_styles', 'id', 1, 10), ('gpkgext_styles', 'id', 2, 20);
        INSERT INTO gpkgext_symbols(id, symbol, title) VALUES
            (100, 'harbour', 'H'), (101, 'light', 'L'), (200, 'harbour', 'H day'), (300, 'buoy', 'B night');
        INSERT INTO gpkgext_sa_reference VALUES
            ('gpkgext_symbols', 'id', 200, 10), ('gpkgext_symbols', 'id', 300, 20),
            ('gpkgext_symbols', 'id', 101, 99);
    """)
    return db


def _look(db, sql, style_id, symbol):
    rows = db.execute(sql["lookup"], {"style_id": style_id, "symbol": symbol}).fetchall()
    return rows[0][0] if rows else None


def test_table_definitions_run(sql):
    _fresh(sql)
    assert len(sql["ddl"]) == 9  # 2 tables from 24-049, 6 tables and 1 view from 24-050


@pytest.mark.parametrize("table, cols, values", [
    ("gpkgext_styles", "style, uri", ("a",)),
    ("gpkgext_symbols", "symbol, title, uri", ("a", "A")),
    ("gpkgext_symbol_content", "format, content, uri", ("image/png", b"x")),
])
def test_uri_optional_and_unique(sql, table, cols, values):
    db = _fresh(sql)
    insert = f"INSERT INTO {table}({cols}) VALUES ({', '.join('?' * (len(values) + 1))})"
    db.execute(insert, (*values, None))
    db.execute(insert, (*values, None))  # several NULL uris are fine
    db.execute(insert, (*values, "https://example.com/1"))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(insert, (*values, "https://example.com/1"))


@pytest.mark.parametrize("style_id, symbol, expected", [
    (1, "harbour", 200),  # the style's own symbol wins over the shared one
    (2, "harbour", 100),  # no own harbour: the shared one
    (3, "harbour", 100),  # a style without a Style annotation gets the shared one
    (2, "buoy", 300),
    (1, "buoy", None),    # never another style's symbol
    (1, "light", 101),    # a GeoDataClass annotation doesn't make a symbol style-own
    (1, "nope", None),
])
def test_lookup(model, sql, style_id, symbol, expected):
    assert _look(model, sql, style_id, symbol) == expected


def test_symbol_of_two_styles(model, sql):
    model.executescript("""
        INSERT INTO gpkgext_symbols(id, symbol, title) VALUES (400, 'mast', 'M');
        INSERT INTO gpkgext_sa_reference VALUES ('gpkgext_symbols', 'id', 400, 10), ('gpkgext_symbols', 'id', 400, 20);
    """)
    assert _look(model, sql, 1, "mast") == _look(model, sql, 2, "mast") == 400
    assert model.execute(sql["check"]).fetchall() == []


def test_check_passes_conforming_data(model, sql):
    assert model.execute(sql["check"]).fetchall() == []


def test_check_reports_duplicate_shared_name(model, sql):
    model.execute("INSERT INTO gpkgext_symbols(id, symbol, title) VALUES (102, 'harbour', 'dup')")
    assert model.execute(sql["check"]).fetchall() == [("harbour", None, 2)]


def test_check_reports_duplicate_within_style(model, sql):
    model.executescript("""
        INSERT INTO gpkgext_symbols(id, symbol, title) VALUES (201, 'harbour', 'dup day');
        INSERT INTO gpkgext_sa_reference VALUES ('gpkgext_symbols', 'id', 201, 10);
    """)
    assert model.execute(sql["check"]).fetchall() == [("harbour", 10, 2)]


def test_check_style_annotation_without_style(model, sql):
    """The #704 fix: grouping by Style annotation, not by style, gives no false duplicate.

    Such data breaks 'exactly one style'; the lookup then treats the orphan
    annotation's symbols as shared, so only the check is asserted here.
    """
    model.executescript("""
        INSERT INTO gpkgext_semantic_annotations(id, type, title) VALUES (30, 'Style', 'orphan');
        INSERT INTO gpkgext_symbols(id, symbol, title) VALUES (500, 'harbour', 'H orphan');
        INSERT INTO gpkgext_sa_reference VALUES ('gpkgext_symbols', 'id', 500, 30);
    """)
    assert model.execute(sql["check"]).fetchall() == []
