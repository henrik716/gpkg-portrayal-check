# gpkg-portrayal-check

Tools and evidence for the requirements of the OGC GeoPackage Extension for Portrayal Information ([OGC 24-050](https://docs.ogc.org/DRAFTS/24-050.html)), whose source is in [opengeospatial/geopackage](https://github.com/opengeospatial/geopackage/tree/main/spec/styling). The extension stores styles, style sheets, symbols and fonts inside a GeoPackage.

The work follows the tasks in [opengeospatial/geopackage#697](https://github.com/opengeospatial/geopackage/issues/697): check a GeoPackage against each requirement by identifier, build the code-sprint examples and reference GeoPackages, and draft the missing style-encoding requirements and the abstract test suite. What this repository shows are proposals for the GeoPackage SWG, not decisions, and it is not a conformance test.

## Contents

| Path | What it is |
|---|---|
| `tools/extract_requirements.py` | Reads the requirement, recommendation and test blocks of 24-050 (and 24-049, Semantic Annotations, which 24-050 refers to) from a clone of `opengeospatial/geopackage`, and writes the snapshot below. |
| `src/gpkg_portrayal/requirements.json` | The snapshot: for each identifier, its file, line, section, `part::` text with the table columns it lists, the example SQL that follows it (run in SQLite, with the columns that result), and the identifiers it refers to. |
| `tests/` | Tests for the tools, run on small fixture documents rather than the live specification. |

## Use

Requires [uv](https://docs.astral.sh/uv/). The specification is expected in a clone next to this one (`../geopackage`).

```sh
uv sync
uv run tools/extract_requirements.py              # ../geopackage, styling + semantic-annotations
uv run tools/extract_requirements.py ../geopackage --spec styling
uv run pytest
```

## License

MIT, see [LICENSE](LICENSE).
