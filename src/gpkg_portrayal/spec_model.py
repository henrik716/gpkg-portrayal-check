"""The tables of 24-050 and 24-049, as the requirement text describes them and as the example SQL creates them.

Both come from the snapshot (requirements.json). The text is what the findings and the validator check
against; the example SQL is compared with it and shown beside it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

SNAPSHOT = Path(__file__).with_name("requirements.json")

# What a column bullet such as "`style_id`, a foreign key to `gpkgext_styles`" says about the column
PRIMARY_KEY = re.compile(r"\bprimary key\b", re.IGNORECASE)
FOREIGN_KEY = re.compile(r"\bforeign key to `(\w+)`", re.IGNORECASE)
OPTIONAL = re.compile(r"\boptional\b", re.IGNORECASE)
BLOB = re.compile(r"\bBLOB\b")
# "a resolvable name to uniquely reference a … entry" makes the column unique; "the value of the key column
# that uniquely identifies the row" (24-049) is about another table's key, so "that uniquely" doesn't count.
UNIQUE = re.compile(r"\bunique\b|(?<!\bthat )\buniquely\b", re.IGNORECASE)
# "The `uri` of a symbol SHALL be unique within the `gpkgext_symbols` table": a part of its own, not a bullet
UNIQUE_PART = re.compile(r"The `(\w+)` of an? [\w ]+? SHALL be unique within the `(\w+)` table", re.IGNORECASE)
AUTOINCREMENT = re.compile(r"\bAUTOINCREMENT\b", re.IGNORECASE)
CREATE_TABLE = re.compile(r"(?=\bCREATE\s+TABLE\b)", re.IGNORECASE)


@dataclass
class TextColumn:
    name: str
    text: str  # the whole bullet, e.g. "`uri`, a resolvable URI"
    primary_key: bool
    foreign_key: str | None
    optional: bool
    blob: bool
    unique: bool
    unique_part: int | None = None  # the part that says so, when it isn't the one that lists the columns


@dataclass
class TextTable:
    name: str
    document: str
    requirement: str
    part: int  # the number of the part (from 1) that lists the columns
    columns: dict[str, TextColumn]


@dataclass
class SqlColumn:
    name: str
    type: str
    notnull: bool
    primary_key: bool
    foreign_key: str | None
    declaration: str  # the line of the example SQL that declares the column


@dataclass
class SqlTable:
    name: str
    document: str
    requirement: str  # the requirement the example SQL follows
    line: int  # where the example SQL block starts
    sql: str  # the CREATE TABLE statement
    columns: dict[str, SqlColumn]
    unique: list[list[str]]  # UNIQUE constraints, each a list of columns
    autoincrement: bool


def load_snapshot(path: Path = SNAPSHOT) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def text_tables(snapshot: dict) -> dict[str, TextTable]:
    """Every table a `part::` lists columns for, with what each column's bullet says about it."""
    tables: dict[str, TextTable] = {}
    for ident, req in snapshot["requirements"].items():
        for number, part in enumerate(req["parts"], start=1):
            table = part.get("table")
            if not table or table in tables:
                continue
            columns: dict[str, TextColumn] = {}
            for column in part["columns"]:
                text = column["text"]
                bullet = ", ".join(f"`{n}`" for n in column["names"]) + (f", {text}" if text else "")
                fk = FOREIGN_KEY.search(text)
                for name in column["names"]:
                    columns[name] = TextColumn(
                        name=name, text=bullet, primary_key=bool(PRIMARY_KEY.search(text)),
                        foreign_key=fk[1] if fk else None, optional=bool(OPTIONAL.search(text)),
                        blob=bool(BLOB.search(text)), unique=bool(UNIQUE.search(text)))
            tables[table] = TextTable(table, req["document"], ident, number, columns)
            for other, other_part in enumerate(req["parts"], start=1):
                for m in UNIQUE_PART.finditer(other_part["text"]):
                    if m[2] == table and m[1] in columns and not columns[m[1]].unique:
                        columns[m[1]].unique, columns[m[1]].unique_part = True, other
    return tables


def statement_for(sql: str, table: str) -> str:
    """The CREATE TABLE statement for one table, out of example SQL that may create several."""
    pattern = re.compile(rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`\[]?{re.escape(table)}\b", re.IGNORECASE)
    for statement in CREATE_TABLE.split(sql):
        if pattern.match(statement.strip()):
            return statement.strip()
    return sql.strip()


def definitions(statement: str) -> list[str]:
    """The column definitions and table constraints of a CREATE TABLE statement, split at top-level commas."""
    start, end = statement.find("("), statement.rfind(")")
    if start < 0 or end < start:
        return []
    parts, depth, current = [], 0, []
    for char in statement[start + 1:end]:
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
            continue
        depth += {"(": 1, ")": -1}.get(char, 0)
        current.append(char)
    parts.append("".join(current))
    return [" ".join(p.split()) for p in parts if p.strip()]


def declaration_of(statement: str, column: str, fallback: str) -> str:
    """The definition of one column, as the example SQL writes it."""
    pattern = re.compile(rf"[\"`\[]?{re.escape(column)}[\"`\]]?\s", re.IGNORECASE)
    for definition in definitions(statement):
        if pattern.match(definition + " "):
            return definition
    return fallback


def sql_tables(snapshot: dict) -> dict[str, SqlTable]:
    """Every table the example SQL creates (examples that don't run are left out)."""
    tables: dict[str, SqlTable] = {}
    for ident, req in snapshot["requirements"].items():
        for example in req["examples"]:
            if not example["runs"]:
                continue
            for name, table in example["tables"].items():
                if name in tables:
                    continue
                statement = statement_for(example["sql"], name)
                foreign_keys = {fk["column"]: fk["table"] for fk in table["foreign_keys"]}
                columns = {
                    c["name"]: SqlColumn(
                        name=c["name"], type=c["type"], notnull=c["notnull"], primary_key=c["pk"] > 0,
                        foreign_key=foreign_keys.get(c["name"]),
                        declaration=declaration_of(statement, c["name"], f"{c['name']} {c['type']}".strip()))
                    for c in table["columns"]
                }
                tables[name] = SqlTable(
                    name=name, document=req["document"], requirement=ident, line=example["line"], sql=statement,
                    columns=columns, unique=table["unique"], autoincrement=bool(AUTOINCREMENT.search(statement)))
    return tables
