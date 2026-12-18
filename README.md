# gpkg-portrayal-check

Tools and evidence for the requirements of the OGC GeoPackage Extension for Portrayal Information ([OGC 24-050](https://docs.ogc.org/DRAFTS/24-050.html)), whose source is in [opengeospatial/geopackage](https://github.com/opengeospatial/geopackage/tree/main/spec/styling). The extension stores styles, style sheets, symbols and fonts inside a GeoPackage.

The work follows the tasks in [opengeospatial/geopackage#697](https://github.com/opengeospatial/geopackage/issues/697): check a GeoPackage against each requirement by identifier, build the code-sprint examples and reference GeoPackages, and draft the missing style-encoding requirements and the abstract test suite. What this repository shows are proposals for the GeoPackage SWG, not decisions, and it is not a conformance test.

The results are published at https://henrik716.github.io/gpkg-portrayal-check/: every requirement of 24-050 and 24-049 with what checks it, the test cases that break it, the findings on its text and the 24-010 results, and [a page on the 24-010 examples](https://henrik716.github.io/gpkg-portrayal-check/examples.html).

## How it fits together

```text
[ 1. THE TEXT ]  tools/extract_requirements.py, python -m gpkg_portrayal.findings
../geopackage (spec/styling, spec/semantic-annotations) ──> requirements.json (with the commit it was read at)
requirements.json ──> spec_model.py      the tables as the text and as the example SQL give them
requirements.json ──────┬──> findings.py ──> reports/findings.md, findings.json
findings/notes.toml ────┘    (findings from reading, each anchored by a quote)

[ 2. GEOPACKAGES ]  python -m gpkg_portrayal.build
GeoPackage 1.4 DDL + the documents' example SQL ──> work/base.gpkg
work/base.gpkg + one of cases/*/*.sql ─────────────> one GeoPackage per case, each breaking one thing
work/base.gpkg + examples/24-010-compusult/examples.sql ──> work/24-010-compusult.gpkg

[ 3. CHECKS ]  python -m gpkg_portrayal.validate
any GeoPackage ──┬──> 24-050 and 24-049, requirement by requirement
                 └──> GeoPackage 1.4, with GDAL's validate_gpkg.py (vendor/)
each result: holds, differs, unspecified, not applicable or not checked

[ 4. THE 24-010 EXAMPLE ]  python -m gpkg_portrayal.examples, .describe
work/24-010-compusult.gpkg + example.toml ──> examples.py ──> reports/24-010-examples.md, which includes
    data/RBT_Europe.gpkg (not shared) ──> describe.py ──> rbt-europe.md
    tech-maven.md (written by hand; nothing copied from Tech Maven's script)
data/RBT_Europe.gpkg ──> tools/symbol_model.py ──> work/rbt-symbol-model-{A,B}.gpkg, and a summary on stdout

[ 5. PAGES ]  python -m gpkg_portrayal.pages (pages.py, visuals.py, home.py)
requirements.json + findings.json ──┬──> docs/index.html          the front page (home.py, status.toml)
+ the validator on the base, every  ├──> docs/requirements.html   every requirement and how it is checked
  case and the example              └──> docs/examples.html       the 24-010 examples, with rbt-europe.md

[ 6. BACK INTO THE TEXT ]  python -m gpkg_portrayal.spec_examples
example.toml ([[spec_table]]) ──> ../geopackage/spec/<document>/sections/examples/<table>.adoc
```

`uv run pytest` runs steps 2, 3 and 5 on every case and fails if `docs/` is out of date. Steps 1, 4 and 6 are run by hand when the specification or the example changes.

## Contents

| Path | What it is |
|---|---|
| `tools/extract_requirements.py` | Reads the requirement, recommendation and test blocks of 24-050 (and 24-049, Semantic Annotations, which 24-050 refers to) from a clone of `opengeospatial/geopackage`, and writes the snapshot below. |
| `src/gpkg_portrayal/requirements.json` | The snapshot: for each identifier, its file, line, section, `part::` text with the table columns it lists, the example SQL that follows it (run in SQLite, with the columns that result), and the identifiers it refers to; for each document, the cross-references (`<<id>>`) that no anchor in it matches. It records the branch and commit of the clone it was read from (now `origin/main` at 57df403). |
| `src/gpkg_portrayal/spec_model.py` | The tables as the requirement text describes them and as the example SQL creates them, built from the snapshot. The text is what is checked; the SQL is an example. |
| `src/gpkg_portrayal/findings.py` | Findings on the text: where the text and the example SQL disagree, what the SQL decides that the text leaves open, what is missing (references, abstract tests, the extension declaration), and editorial slips. |
| `findings/notes.toml` | Findings from reading, each anchored by a quote that is looked up on every run, and notes on findings: who answered, and whether a finding is set aside as intended or explained. |
| [`reports/findings.md`](reports/findings.md) | The findings, grouped by requirement (generated, with `src/gpkg_portrayal/findings.json` for the pages). |
| `src/gpkg_portrayal/validate.py` | Checks a GeoPackage against 24-050 and 24-049 requirement by requirement, and against GeoPackage 1.4 with GDAL's `validate_gpkg.py`. Each result is one of: holds, differs, unspecified (the GeoPackage does something the text doesn't settle; the result names the finding on the text), not applicable, not checked. |
| `src/gpkg_portrayal/vendor/` | GDAL's `validate_gpkg.py` (MIT), copied unchanged and pinned to a GDAL commit; see its README. |
| `src/gpkg_portrayal/build.py` | Builds the base GeoPackage: GeoPackage 1.4 core tables from the specification's DDL, one feature table, and the portrayal and semantic-annotation tables from the documents' own example SQL, holding one style. |
| `cases/` | SQL applied to the base GeoPackage, each breaking one thing, with a header that says what the validator should report. `cases/valid/` breaks nothing. |
| [`examples/24-010-compusult/`](examples/24-010-compusult/README.md) | The tables of Compusult's RBT GeoPackage from the 2024 code sprint, transcribed from the figures of OGC 24-010 Annex B, with every value the figures don't show marked as a stand-in. |
| `src/gpkg_portrayal/describe.py` | Reads a GeoPackage that can't be shared (kept in the git-ignored `data/`, such as `RBT_Europe.gpkg`, the Europe export from the same sprint run) into a Markdown section of its example: its portrayal rows, what each BLOB holds, the validator's results, and what it answers of the example's questions. The report and the examples page include that section, so they build without the file. |
| `src/gpkg_portrayal/examples.py` | Builds an example, checks it, and sorts the results into evidence and results that rest on a stand-in, with the questions that would settle the latter. |
| [`reports/24-010-examples.md`](reports/24-010-examples.md) | The report on the 24-010 examples (generated). |
| `src/gpkg_portrayal/spec_examples.py` | Writes the example tables of 24-050 and 24-049 in the clone of the specification, from the same transcription: one file per database table (`sections/examples/<table>.adoc`), which the clause files include next to the table's requirement, under the anchors the documents refer to, with each BLOB described by what the figure shows. A table too wide for the page is split into parts. |
| `tools/symbol_model.py` | Tries the symbol model proposed on [#697](https://github.com/opengeospatial/geopackage/issues/697) (unique symbol URIs, symbols linked to styles through `Style` semantic annotations, a lookup rule) on `RBT_Europe.gpkg`: rewrites its symbol tables in two variants in `work/` and resolves every symbol name its style sheets ask for. A proposal, not a decision of the SWG. |
| `src/gpkg_portrayal/pages.py` | Writes the pages in `docs/`, which GitHub Pages serves: `index.html` (the front page), `requirements.html` (every requirement and how it is checked) and `examples.html` (the 24-010 examples). They are built from the snapshot, the findings, and the validator's results on the base GeoPackage, every case and the example, and hold no build date. |
| `src/gpkg_portrayal/home.py`, `status.toml` | The front page: a map drawn for it, with callouts to the tables that give each part of its look; the five steps from the data to the map; one style rule in the four style sheet formats; cards for the other pages; and where the items of #697 stand. `status.toml` is written by hand: update it when a pull request is opened or merged. |
| `src/gpkg_portrayal/visuals.py` | The figures on the pages, as inline SVG and HTML: the tables of the two documents and their references, every requirement at a glance, the findings by category, the 24-010 results by outcome, and what the example's semantic annotations tie together. |
| `tests/` | Tests for the tools, run on small fixture documents rather than the live specification. |

## Use

Requires [uv](https://docs.astral.sh/uv/). The specification is expected in a clone next to this one (`../geopackage`).

```sh
uv sync
uv run tools/extract_requirements.py              # ../geopackage, styling + semantic-annotations
uv run tools/extract_requirements.py ../geopackage --spec styling
uv run python -m gpkg_portrayal.findings          # reports/findings.md, after extracting
uv run python -m gpkg_portrayal.validate my.gpkg  # --json out.json, --resolve (looks up http(s) URIs), --strict
uv run python -m gpkg_portrayal.build             # work/base.gpkg; --case cases/fonts/woff-font.sql for a case
uv run python -m gpkg_portrayal.build --example 24-010-compusult   # work/24-010-compusult.gpkg
uv run python -m gpkg_portrayal.examples          # reports/24-010-examples.md
uv run python -m gpkg_portrayal.describe          # examples/24-010-compusult/rbt-europe.md, if data/RBT_Europe.gpkg is here
uv run tools/symbol_model.py                      # the #697 symbol model on data/RBT_Europe.gpkg; models in work/
uv run python -m gpkg_portrayal.spec_examples     # the example tables in ../geopackage; --check writes nothing
uv run python -m gpkg_portrayal.pages             # docs/; --check writes nothing
uv run pytest                                     # also builds and checks every case, and that docs/ is current
```

The GDAL Python bindings are optional. Without them, GDAL's validator skips parsing geometry WKB and gridded-coverage tiles, and the validator reports that as not checked.

## License

MIT, see [LICENSE](LICENSE).
