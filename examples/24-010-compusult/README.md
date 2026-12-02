# 24-010 examples: Compusult's RBT GeoPackage

[OGC 24-010](https://docs.ogc.org/per/24-010.html) is the Engineering Report of the March 2024 code sprint on Releasable Basemap Tiles (RBT) in GeoPackage. The draft extensions for portrayal (now 24-050) and semantic annotations (now 24-049) were assembled in it. Its Annex B, section B.1.2, shows the tables of an RBT GeoPackage made by Compusult's WES GeoPackager, as DBeaver screenshots. This folder transcribes those tables, so that the validator can check them against the current text. The report is [reports/24-010-examples.md](../../reports/24-010-examples.md).

| File | What it is |
|---|---|
| `examples.sql` | The transcription, applied to a GeoPackage that has the core tables and the empty 24-050 and 24-049 tables. Each table has a header naming its figure, what the figure shows, and what stands in for the rest. |
| `example.toml` | The stand-ins (placeholders and stubs), the questions for Compusult, how each validator result is grouped (evidence, or resting on a stand-in), and the mapping of 24-010's `/req/rbt/*` identifiers. |
| `tech-maven.md` | A description of the other producer 24-010 links, Tech Maven's `tiles_to_rbt_gpkg.py`. Its repository has no licence, so nothing is copied from it. The report includes this file. |

## Provenance

Transcribed by Claude on 2026-12-02 from the figure images of the HTML edition of 24-010. Only what a figure shows is transcribed. A value a figure cuts off ends in "…" in `examples.sql`.

| Figure | Table | Shown | Transcribed |
|---|---|---|---|
| B.4 | `gpkg_contents` | all 4 rows | all; two descriptions are cut off by the column width |
| B.5 | `gpkg_tile_matrix_set` | all 4 rows | all |
| B.6 | `gpkg_tile_matrix` | filtered to `cultural`: zoom levels 0 to 13 | those, with the pixel sizes rounded as shown; zoom level 0 of the other tables is a stub |
| B.11 | `gpkgext_vt_layers` | filtered to `cultural`: one row (id 15) | that row; rows 43 to 56 are stubs, because B.23 refers to them |
| B.13 | `gpkgext_styles` | all 8 rows | all |
| B.14 | `gpkgext_stylesheets` | 8 rows; of each style sheet its size and first characters | `id`, `style_id`, `format`; the style sheets are placeholders |
| B.15, B.21 | the input style RBT-TPC-3395 | its top-level keys, `sources`, `sprite` and `glyphs` | used for the placeholder of style sheet 7, without `owner`, `metadata` and `layers` |
| B.16 | `gpkgext_symbol_content` | all 5 rows; of each sheet its size and the start of the PNG | `id`, `format`, `uri`; the sheets are placeholders (1 × 1 PNG) |
| B.17 | the sprite metadata of one symbol | one entry | not transcribed; it agrees with row 1 of B.19 (a test checks that) |
| B.18 | `gpkgext_symbols` | all 9 rows | all |
| B.19 | `gpkgext_symbol_images` | all 9 rows | all |
| B.20 | `gpkgext_fonts` | all 13 rows; of each BLOB its size and first characters | `id`, `name`, which BLOBs are NULL; `font` and `glyphs` are placeholders |
| B.22 | `gpkgext_semantic_annotations` | all 4 rows | all |
| B.23 | `gpkgext_sa_reference` | 26 rows from the middle, without the header row | those 26, in the column order of 24-049 |
| B.24 | `gpkg_extensions` | all 13 rows | all; nothing else is registered |

Figures B.7 to B.10 and B.12 (MBTiles, TileJSON, tiles, `gpkgext_vt_fields`) aren't transcribed: they concern vector tiles, which 24-050 doesn't cover. Figures B.1 to B.3 show the producer's input.

## Use

```sh
uv run python -m gpkg_portrayal.build --example 24-010-compusult      # work/24-010-compusult.gpkg
uv run python -m gpkg_portrayal.validate work/24-010-compusult.gpkg
uv run python -m gpkg_portrayal.examples 24-010-compusult             # reports/24-010-examples.md
```

`gpkg_portrayal.examples` exits with 1 if a rule in `example.toml` matches no result, or names a stand-in or question that doesn't exist. When the specification or the validator changes, that shows which groupings need another look.
