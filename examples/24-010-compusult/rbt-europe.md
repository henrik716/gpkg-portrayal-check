On 2026-12-03 Jérôme St-Louis (Ecere) shared `RBT_Europe.gpkg`, a 10 GB GeoPackage from the sprint, and agreed to its results being shown here ([#697](https://github.com/opengeospatial/geopackage/issues/697)). Its style URIs are paths in Compusult's WES, its `gpkg_contents` rows are dated about 12 minutes after those in Figure B.4, and its BLOBs have the sizes the figures show, so it is a Europe export from the same run as the figures, with fewer styles. The file isn't in this repository. This section shows its portrayal rows and what its BLOBs hold, so the stand-ins and questions above can be read against the real thing.

Written by `uv run python -m gpkg_portrayal.describe` from `data/RBT_Europe.gpkg` (10476480512 bytes). Don't edit it by hand.

**Same run as the figures.** 26 of the 26 BLOBs in its portrayal tables have a size, to the byte, that the figures show for the same column (`gpkgext_stylesheets.stylesheet` 5 of 5; `gpkgext_symbol_content.content` 5 of 5; `gpkgext_fonts.font` 3 of 3; `gpkgext_fonts.glyphs` 13 of 13).

**Validator results.** Checked against `opengeospatial/geopackage` origin/main at 57df403: 43 holds, 7 differs, 3 unspecified, 2 not-applicable, 6 not-checked. All but *holds*:

- *differs*: /req/geopackage-styling/styles part 1, `uri` is a URI. Values of `gpkgext_styles.uri` that aren't URIs. For example: …/WebEnterpriseSuite/wes/support/common/GPKGUpload/hFE2WZRP_fxYB_XjzC_D094_S3ozZ6B23B3L/RBT-TLM-SATELLITE-3395.json
- *not-checked*: /req/geopackage-styling/styles part 1, `uri` resolves. Whether the values of `gpkgext_styles.uri` resolve: run with --resolve.
- *unspecified*: /req/geopackage-styling/symbols part 1, extra columns. Columns of `gpkgext_symbols` the text doesn't list: title. (finding `columns/gpkgext_symbols/title`)
- *differs*: /req/geopackage-styling/symbols part 1, `uri` is a URI. Values of `gpkgext_symbols.uri` that aren't URIs. For example: row 1: 'aerial-tower-communication'
- *not-checked*: /req/geopackage-styling/symbols part 1, `uri` resolves. Whether the values of `gpkgext_symbols.uri` resolve: run with --resolve.
- *differs*: /req/geopackage-styling/symbols part 2, unique values. The text says these values are unique. For example: 5 rows have `uri` = 'aerial-tower-communication'
- *differs*: /rec/geopackage-styling/symbol-uris part 2, unique URIs. URIs that are not unique. For example: 5 rows have 'aerial-tower-communication'
- *not-checked*: /req/geopackage-styling/symbol-styles part 1, symbols of a style. Which styles a symbol is meant for isn't recorded: 0 symbol reference(s) in Style annotations were found (through the view `style_symbols`, whose key column is `id`).
- *not-applicable*: /req/geopackage-styling/symbol-styles part 3, one style per Style annotation. There are no semantic annotations of the `Style` type.
- *differs*: /req/geopackage-styling/symbol-styles part 5, symbol names are unique. Symbol names that occur more than once for a style, or among the symbols no Style annotation covers (the text's own query returns these rows). For example: 5 symbols named 'aerial-tower-communication' that have no Style annotation
- *unspecified*: /req/geopackage-styling/fonts part 1, NULL values. `font` is NULL in 10 rows; the text doesn't call it optional. For example: row 1 (finding `nullable/gpkgext_fonts/font`)
- *differs*: /req/geopackage-styling/fonts part 1, font is TrueType or OpenType. Fonts that are neither TrueType nor OpenType. For example: row 11: an HTML page titled “fonts/noto-sans/NotoSans-Bold.ttf at master · openmaptiles/fonts · GitHub”, gzipped
- *differs*: /req/geopackage-styling/mapboxgl-style part 2, source refers to a GeoDataClass. Sources whose `url` (`data` for `geojson`, `geoDataClass` where a `vector`, `raster` or `raster-dem` source sets it) isn't a GeoDataClass that semantic annotations associate with data here (annotations of `type` GeoDataClass, the value 24-049 names in a note). For example: …//tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/data/CULTURAL.json, which annotates nothing here as a GeoDataClass
- *not-checked*: /req/geopackage-styling/mapboxgl-style part 3, source-layer is a feature type. Layers whose feature types couldn't be found. For example: row 1: layer 'forest' has `source-layer` 'forest'; its source doesn't refer to a GeoDataClass here
- *not-applicable*: /req/geopackage-styling/mapboxgl-style part 4, source-layer where several feature types. No source's GeoDataClass has more than one feature type here.
- *not-checked*: /req/geopackage-semantic/semantic-annotations part 1, `uri` resolves. Whether the values of `gpkgext_semantic_annotations.uri` resolve: run with --resolve.
- *not-checked*: GeoPackage 1.4, gdal validate_gpkg. GDAL's validate_gpkg.py stopped: foreign key mismatch - "gpkgext_content_types" referencing "gpkg_contents"
- *unspecified*: GeoPackage 1.4 Req 59, extension name. Registered as `nsg_rbt`: the documents don't name their extensions. (finding `extension-declaration/styling`)

**The portrayal tables.** Rows, and what each BLOB holds:

`gpkg_contents`: `physical` (vector-tiles, 2024-03-26 17:39:11.786Z); `hillshade3395` (tiles, 2024-03-26 17:39:11.793Z); `cultural` (vector-tiles, 2024-03-26 17:39:11.810Z).

`gpkgext_styles`: 5 styles, `RBT-TLM-SATELLITE-3395`, `RBT-JOG-SATELLITE-3395`, `RBT-TLM-3395`, `RBT-TPC-3395`, `RBT-JOG-3395`. Each `uri` is a path on the producing machine that ends in the style's name and `.json`, such as `…/RBT-TLM-SATELLITE-3395.json`.

`gpkgext_stylesheets`: one per style, each a Mapbox GL style sheet:

- row 1 (RBT-TLM-SATELLITE-3395): mbstyle, 193872 bytes, 199 layers; sources `CULTURAL` (vector, `url` `…/data/CULTURAL.json`), `PHYSICAL` (vector, `url` `…/data/PHYSICAL.json`), `IMAGERY` (raster, `url` `…/data/IMAGERY.json`); `sprite` `…/styles/RBT-TLM-SATELLITE-3395/sprite`.
- row 2 (RBT-JOG-SATELLITE-3395): mbstyle, 168770 bytes, 168 layers; sources `CULTURAL` (vector, `url` `…/data/CULTURAL.json`), `PHYSICAL` (vector, `url` `…/data/PHYSICAL.json`), `IMAGERY` (raster, `url` `…/data/IMAGERY.json`); `sprite` `…/styles/RBT-JOG-SATELLITE-3395/sprite`.
- row 3 (RBT-TLM-3395): mbstyle, 168698 bytes, 182 layers; sources `CULTURAL` (vector, `url` `…/data/CULTURAL.json`), `PHYSICAL` (vector, `url` `…/data/PHYSICAL.json`), `HILLSHADE` (raster, `url` `…/data/HILLSHADE.json`); `sprite` `…/styles/RBT-TLM-3395/sprite`.
- row 4 (RBT-TPC-3395): mbstyle, 150219 bytes, 146 layers; sources `CULTURAL` (vector, `url` `…/data/CULTURAL.json`), `PHYSICAL` (vector, `url` `…/data/PHYSICAL.json`), `HILLSHADE` (raster, `url` `…/data/HILLSHADE.json`); `sprite` `…/styles/RBT-TPC-3395/sprite`.
- row 5 (RBT-JOG-3395): mbstyle, 146855 bytes, 153 layers; sources `CULTURAL` (vector, `url` `…/data/CULTURAL.json`), `PHYSICAL` (vector, `url` `…/data/PHYSICAL.json`), `HILLSHADE` (raster, `url` `…/data/HILLSHADE.json`); `sprite` `…/styles/RBT-JOG-3395/sprite`.

`gpkgext_symbol_content`:

- row 1: image/png, 27690 bytes, 520 × 321 pixels; `uri` `…/styles/RBT-TLM-SATELLITE-3395/sprite`.
- row 2: image/png, 27690 bytes, 520 × 321 pixels; `uri` `…/styles/RBT-JOG-SATELLITE-3395/sprite`.
- row 3: image/png, 137121 bytes, 1019 × 524 pixels; `uri` `…/styles/RBT-TLM-3395/sprite`.
- row 4: image/png, 137121 bytes, 1019 × 524 pixels; `uri` `…/styles/RBT-TPC-3395/sprite`.
- row 5: image/png, 137121 bytes, 1019 × 524 pixels; `uri` `…/styles/RBT-JOG-3395/sprite`.

5 sheets, 2 different images (by SHA-256).

`gpkgext_symbols`: 328 rows for 72 names; `uri` equals `symbol` in 328 of them.

`gpkgext_symbol_images`: 328 rows; one per symbol; per sheet 1: 56, 2: 56, 3: 72, 4: 72, 5: 72; `pixel_ratio` 1; every rectangle lies on its sheet.

`gpkgext_fonts`:

- row 1 (`NGATopo_Cn_bld`): `font` NULL; `glyphs` 117764 bytes, a zip of 256 files at its top level, such as `38144-38399.pbf`.
- row 2 (`NGATopo_Cn_ita`): `font` NULL; `glyphs` 128226 bytes, a zip of 256 files at its top level, such as `64768-65023.pbf`.
- row 3 (`NGATopo_Cn_reg`): `font` NULL; `glyphs` 115541 bytes, a zip of 256 files at its top level, such as `55040-55295.pbf`.
- row 4 (`NGATopo_LtCn_ita`): `font` NULL; `glyphs` 124686 bytes, a zip of 256 files at its top level, such as `31744-31999.pbf`.
- row 5 (`NGATopo_LtCn_reg`): `font` NULL; `glyphs` 112031 bytes, a zip of 256 files at its top level, such as `30976-31231.pbf`.
- row 6 (`NGATopo_barcode`): `font` NULL; `glyphs` 44047 bytes, a zip of 256 files at its top level, such as `55552-55807.pbf`.
- row 7 (`NGATopo_bi`): `font` NULL; `glyphs` 138602 bytes, a zip of 256 files at its top level, such as `29184-29439.pbf`.
- row 8 (`NGATopo_bld`): `font` NULL; `glyphs` 123574 bytes, a zip of 256 files at its top level, such as `42752-43007.pbf`.
- row 9 (`NGATopo_ita`): `font` NULL; `glyphs` 134411 bytes, a zip of 256 files at its top level, such as `43008-43263.pbf`.
- row 10 (`NGATopo_reg`): `font` NULL; `glyphs` 121473 bytes, a zip of 256 files at its top level, such as `46336-46591.pbf`.
- row 11 (`NotoSansBold`): `font` 31551 bytes, an HTML page titled “fonts/noto-sans/NotoSans-Bold.ttf at master · openmaptiles/fonts · GitHub”, gzipped; `glyphs` 21184053 bytes, a zip of 256 files at its top level, such as `55808-56063.pbf`.
- row 12 (`NotoSansItalic`): `font` 31544 bytes, an HTML page titled “fonts/noto-sans/NotoSans-Italic.ttf at master · openmaptiles/fonts · GitHub”, gzipped; `glyphs` 20340265 bytes, a zip of 256 files at its top level, such as `62464-62719.pbf`.
- row 13 (`NotoSansRegular`): `font` 31578 bytes, an HTML page titled “fonts/noto-sans/NotoSans-Regular.ttf at master · openmaptiles/fonts · GitHub”, gzipped; `glyphs` 20300271 bytes, a zip of 256 files at its top level, such as `32000-32255.pbf`.

`gpkgext_semantic_annotations`: 1: GeoDataClass `physical`, `http://www.opengis.net/def/geodataclass/NSG/0/rbt-physical`; 2: GeoDataClass `hillshade`, `http://www.opengis.net/def/geodataclass/NSG/0/rbt-hillshade`; 3: GeoDataClass `cultural`, `http://www.opengis.net/def/geodataclass/NSG/0/rbt-cultural`.

`gpkgext_sa_reference`: 56 rows for `gpkgext_vt_layers`, 13 rows for `gpkgext_styles`, 1 row for `gpkg_contents`. The styles' GeoDataClasses: RBT-TLM-SATELLITE-3395: cultural, physical; RBT-JOG-SATELLITE-3395: cultural, physical; RBT-TLM-3395: cultural, hillshade, physical; RBT-TPC-3395: cultural, hillshade, physical; RBT-JOG-3395: cultural, hillshade, physical.

`gpkg_extensions`: 13 rows `nsg_rbt` (`OGC 24-010`).

`gpkgext_vt_layers`: 42 layers of `cultural`, 14 layers of `physical`. Source layers that the style sheets use but that aren't among them: `grain_elevator_srf` (CULTURAL), `grain_elevator` (CULTURAL), `mountain_label` (PHYSICAL).

**What it answers of the questions for Compusult above:**

- Question 1: Yes: it has all of them.
- Question 2: As the tile server served them: each source's `url` is a TileJSON on the tile server, such as `https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/data/CULTURAL.json`, and no source has a `geoDataClass`.
- Question 3: 520 × 321, 1019 × 524 pixels; every rectangle in `gpkgext_symbol_images` lies on its sheet.
- Question 4: `NotoSansBold`: an HTML page titled “fonts/noto-sans/NotoSans-Bold.ttf at master · openmaptiles/fonts · GitHub”, gzipped; `NotoSansItalic`: an HTML page titled “fonts/noto-sans/NotoSans-Italic.ttf at master · openmaptiles/fonts · GitHub”, gzipped; `NotoSansRegular`: an HTML page titled “fonts/noto-sans/NotoSans-Regular.ttf at master · openmaptiles/fonts · GitHub”, gzipped.
- Question 5: 3328 files, all named {rangeLo-rangeHi}.pbf, at the top level of each zip.
