-- The portrayal and semantic-annotation tables of an RBT GeoPackage made by Compusult in the March 2024 code
-- sprint, as far as OGC 24-010 (https://docs.ogc.org/per/24-010.html) shows them in Annex B, Figures B.4 and
-- B.11 to B.24. The figures are DBeaver screenshots: what they show is transcribed here as it appears, and
-- nothing else is. Where a table needs a value the figures don't show, the value is a stand-in, marked
-- "placeholder" (a value of a table 24-050 or 24-049 defines) or "stub" (a row or table of another extension,
-- or of the GeoPackage core, that exists only so references resolve). example.toml lists every stand-in and
-- which results rest on it.
--
-- This is applied by `uv run python -m gpkg_portrayal.build --example 24-010-compusult` to a GeoPackage that
-- has the GeoPackage 1.4 core tables (with the three SRS rows the core requires) and the 24-050 and 24-049
-- tables, created with the example SQL of the documents. It registers nothing else: the registrations are
-- those of Figure B.24.

-- === gpkg_spatial_ref_sys: stub ===
-- Every table here uses srs_id 3395 (Figure B.4). The row itself isn't in the figures; this is EPSG:3395 as
-- GDAL writes it.
INSERT INTO gpkg_spatial_ref_sys (srs_name, srs_id, organization, organization_coordsys_id, definition, description)
VALUES ('WGS 84 / World Mercator', 3395, 'EPSG', 3395,
  'PROJCS["WGS 84 / World Mercator",GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AUTHORITY["EPSG","4326"]],PROJECTION["Mercator_1SP"],PARAMETER["central_meridian",0],PARAMETER["scale_factor",1],PARAMETER["false_easting",0],PARAMETER["false_northing",0],UNIT["metre",1,AUTHORITY["EPSG","9001"]],AXIS["Easting",EAST],AXIS["Northing",NORTH],AUTHORITY["EPSG","3395"]]',
  'stub: not shown in OGC 24-010');

-- === gpkg_contents: Figure B.4, all four rows ===
-- Two descriptions are cut off by the column width in the figure; "…" marks the cut. The rowids follow the
-- order of the figure, which gpkgext_sa_reference relies on (rowid 4 is imagery, Figure B.23).
INSERT INTO gpkg_contents (rowid, table_name, data_type, identifier, description, last_change, min_x, min_y, max_x, max_y, srs_id) VALUES
  (1, 'physical', 'vector-tiles', 'physical', 'water', '2024-03-26T17:26:48.723Z',
   -20037508.342789244, -19994875.533921562, 20037508.342789244, 19994875.53392155, 3395),
  (2, 'hillshade3395', 'tiles', 'hillshade', 'Hillshade generated with SRTM data courtesy of…', '2024-03-26T17:26:48.730Z',
   -20035356.5370322, -7688556.87605075, 20034462.430622894, 11672080.668577183, 3395),
  (3, 'cultural', 'vector-tiles', 'cultural', 'A tileset created for Army Geospatial Center''s (A…', '2024-03-26T17:26:48.744Z',
   -20037508.342789244, -19994875.533921562, 20037508.342789244, 19994875.53392155, 3395),
  (4, 'imagery', 'tiles', 'imagery', 'Global Imagery Basemap', '2024-03-26T17:26:48.767Z',
   -20037508.342789244, -15454428.346425207, 20037508.342789244, 18722101.52050451, 3395);

-- === The four tile tables: stubs; gpkg_tile_matrix_set: Figure B.5; gpkg_tile_matrix: Figure B.6 and stubs ===
-- The tile tables exist so that gpkg_contents and gpkg_extensions (tile_data, Figure B.24) refer to tables
-- that exist. They hold no tiles (Figure B.8 shows tiles of physical). The tile matrix tables use the DDL of
-- GeoPackage 1.4 (Annex C). Figure B.5 shows all four rows of gpkg_tile_matrix_set. Figure B.6 is filtered
-- to table_name = 'cultural' and shows zoom levels 0 to 13, with the pixel sizes rounded as shown; for the
-- other three tables only zoom level 0 is a stub (GDAL's validate_gpkg.py stops on a tile table without
-- gpkg_tile_matrix rows).
CREATE TABLE gpkg_tile_matrix_set (
  table_name TEXT NOT NULL PRIMARY KEY,
  srs_id INTEGER NOT NULL,
  min_x DOUBLE NOT NULL,
  min_y DOUBLE NOT NULL,
  max_x DOUBLE NOT NULL,
  max_y DOUBLE NOT NULL,
  CONSTRAINT fk_gtms_table_name FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name),
  CONSTRAINT fk_gtms_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys (srs_id)
);
CREATE TABLE gpkg_tile_matrix (
  table_name TEXT NOT NULL,
  zoom_level INTEGER NOT NULL,
  matrix_width INTEGER NOT NULL,
  matrix_height INTEGER NOT NULL,
  tile_width INTEGER NOT NULL,
  tile_height INTEGER NOT NULL,
  pixel_x_size DOUBLE NOT NULL,
  pixel_y_size DOUBLE NOT NULL,
  CONSTRAINT pk_ttm PRIMARY KEY (table_name, zoom_level),
  CONSTRAINT fk_tmm_table_name FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name)
);
CREATE TABLE physical (id INTEGER PRIMARY KEY AUTOINCREMENT, zoom_level INTEGER NOT NULL, tile_column INTEGER NOT NULL, tile_row INTEGER NOT NULL, tile_data BLOB NOT NULL, UNIQUE (zoom_level, tile_column, tile_row));
CREATE TABLE hillshade3395 (id INTEGER PRIMARY KEY AUTOINCREMENT, zoom_level INTEGER NOT NULL, tile_column INTEGER NOT NULL, tile_row INTEGER NOT NULL, tile_data BLOB NOT NULL, UNIQUE (zoom_level, tile_column, tile_row));
CREATE TABLE cultural (id INTEGER PRIMARY KEY AUTOINCREMENT, zoom_level INTEGER NOT NULL, tile_column INTEGER NOT NULL, tile_row INTEGER NOT NULL, tile_data BLOB NOT NULL, UNIQUE (zoom_level, tile_column, tile_row));
CREATE TABLE imagery (id INTEGER PRIMARY KEY AUTOINCREMENT, zoom_level INTEGER NOT NULL, tile_column INTEGER NOT NULL, tile_row INTEGER NOT NULL, tile_data BLOB NOT NULL, UNIQUE (zoom_level, tile_column, tile_row));
INSERT INTO gpkg_tile_matrix_set (table_name, srs_id, min_x, min_y, max_x, max_y) VALUES
  ('physical', 3395, -20037508.342789244, -20037508.342789244, 20037508.342789244, 20037508.342789244),
  ('hillshade3395', 3395, -20037508.342789244, -20037508.342789244, 20037508.342789244, 20037508.342789244),
  ('cultural', 3395, -20037508.342789244, -20037508.342789244, 20037508.342789244, 20037508.342789244),
  ('imagery', 3395, -20037508.342789244, -20037508.342789244, 20037508.342789244, 20037508.342789244);
INSERT INTO gpkg_tile_matrix (table_name, zoom_level, matrix_width, matrix_height, tile_width, tile_height, pixel_x_size, pixel_y_size) VALUES
  ('cultural', 0, 1, 1, 256, 256, 156543.033928041, 156543.033928041),
  ('cultural', 1, 2, 2, 256, 256, 78271.5169640205, 78271.5169640205),
  ('cultural', 2, 4, 4, 256, 256, 39135.7584820102, 39135.7584820102),
  ('cultural', 3, 8, 8, 256, 256, 19567.8792410051, 19567.8792410051),
  ('cultural', 4, 16, 16, 256, 256, 9783.9396205026, 9783.9396205026),
  ('cultural', 5, 32, 32, 256, 256, 4891.9698102513, 4891.9698102513),
  ('cultural', 6, 64, 64, 256, 256, 2445.9849051256, 2445.9849051256),
  ('cultural', 7, 128, 128, 256, 256, 1222.9924525628, 1222.9924525628),
  ('cultural', 8, 256, 256, 256, 256, 611.4962262814, 611.4962262814),
  ('cultural', 9, 512, 512, 256, 256, 305.7481131407, 305.7481131407),
  ('cultural', 10, 1024, 1024, 256, 256, 152.8740565704, 152.8740565704),
  ('cultural', 11, 2048, 2048, 256, 256, 76.4370282852, 76.4370282852),
  ('cultural', 12, 4096, 4096, 256, 256, 38.2185141426, 38.2185141426),
  ('cultural', 13, 8192, 8192, 256, 256, 19.1092570713, 19.1092570713),
  -- stubs: zoom level 0 of the other three
  ('physical', 0, 1, 1, 256, 256, 156543.033928041, 156543.033928041),
  ('hillshade3395', 0, 1, 1, 256, 256, 156543.033928041, 156543.033928041),
  ('imagery', 0, 1, 1, 256, 256, 156543.033928041, 156543.033928041);

-- === gpkgext_vt_layers: Figure B.11 (one row), and stubs ===
-- Figure B.11 is filtered to table_name = 'cultural' and shows one row, id 15; its columns are used for the
-- table. The vector tiles extension that defines this table isn't part of 24-050. Rows 43 to 56 are stubs:
-- Figure B.23 annotates them, and nothing else about them is shown.
CREATE TABLE gpkgext_vt_layers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  table_name TEXT,
  name TEXT,
  description TEXT,
  attributes_table_name TEXT,
  minzoom INTEGER,
  maxzoom INTEGER,
  geometry_dimension INTEGER
);
INSERT INTO gpkgext_vt_layers (id, table_name, name, description, attributes_table_name, minzoom, maxzoom, geometry_dimension)
VALUES (15, 'cultural', 'adm0_labels', '', NULL, 0, 13, 0);
WITH RECURSIVE n(id) AS (SELECT 43 UNION ALL SELECT id + 1 FROM n WHERE id < 56)
INSERT INTO gpkgext_vt_layers (id, name) SELECT id, 'stub: not shown in OGC 24-010' FROM n;

-- === gpkgext_vt_fields, gpkgext_content_types: stubs ===
-- Registered in Figure B.24. Figure B.12 shows gpkgext_vt_fields; neither table is transcribed here, and they
-- are left empty.
CREATE TABLE gpkgext_vt_fields (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE gpkgext_content_types (id INTEGER PRIMARY KEY AUTOINCREMENT);

-- === gpkgext_styles: Figure B.13, all eight rows ===
INSERT INTO gpkgext_styles (id, style, description, uri) VALUES
  (1, 'RBT-TLM-OVERLAY-3395', 'RBT-TLM-OVERLAY-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-OVERLAY-3395/style.json'),
  (2, 'RBT-TLM-3DBLDG-3395', 'RBT-TLM-3DBLDG-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-3DBLDG-3395/style.json'),
  (3, 'RBT-TLM-DARK-3395', 'RBT-TLM-DARK-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-DARK-3395/style.json'),
  (4, 'RBT-TLM-SATELLITE-3395', 'RBT-TLM-SATELLITE-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-SATELLITE-3395/style.json'),
  (5, 'RBT-JOG-SATELLITE-3395', 'RBT-JOG-SATELLITE-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-JOG-SATELLITE-3395/style.json'),
  (6, 'RBT-TLM-3395', 'RBT-TLM-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-3395/style.json'),
  (7, 'RBT-TPC-3395', 'RBT-TPC-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TPC-3395/style.json'),
  (8, 'RBT-JOG-3395', 'RBT-JOG-3395 mbstyle style document', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-JOG-3395/style.json');

-- === gpkgext_stylesheets: Figure B.14, all eight rows; the style sheets are placeholders ===
-- id, style_id and format are as shown. Of each style sheet the figure shows the size and the start,
-- {"version":8,"name":"RBT-…. Row 7 is rebuilt from Figures B.15 and B.21, which show the style RBT-TPC-3395
-- as the tile server served it (the input to Compusult's producer), with `owner`, `metadata` and the 146
-- `layers` left out. Whether the producer stored it unchanged isn't shown. The other rows hold only `version`
-- and `name`, with empty `sources` and `layers`.
-- Sizes in Figure B.14: 212126, 194721, 193959, 193872, 168770, 168698, 150219, 146855 bytes.
INSERT INTO gpkgext_stylesheets (id, style_id, format, stylesheet) VALUES
  (1, 1, 'mbstyle', CAST('{"version":8,"name":"RBT-TLM-OVERLAY-3395","sources":{},"layers":[]}' AS BLOB)),
  (2, 2, 'mbstyle', CAST('{"version":8,"name":"RBT-TLM-3DBLDG-3395","sources":{},"layers":[]}' AS BLOB)),
  (3, 3, 'mbstyle', CAST('{"version":8,"name":"RBT-TLM-DARK-3395","sources":{},"layers":[]}' AS BLOB)),
  (4, 4, 'mbstyle', CAST('{"version":8,"name":"RBT-TLM-SATELLITE-3395","sources":{},"layers":[]}' AS BLOB)),
  (5, 5, 'mbstyle', CAST('{"version":8,"name":"RBT-JOG-SATELLITE-3395","sources":{},"layers":[]}' AS BLOB)),
  (6, 6, 'mbstyle', CAST('{"version":8,"name":"RBT-TLM-3395","sources":{},"layers":[]}' AS BLOB)),
  (7, 7, 'mbstyle', CAST('{"version":8,"name":"RBT-TPC-3395","sources":{"CULTURAL":{"url":"https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/data/CULTURAL.json","type":"vector"},"PHYSICAL":{"url":"https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/data/PHYSICAL.json","type":"vector"},"HILLSHADE":{"tileSize":256,"type":"raster","url":"https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/data/HILLSHADE.json"}},"sprite":"https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TPC-3395/sprite","glyphs":"https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/fonts/{fontstack}/{range}.pbf","layers":[],"id":"RBT-TPC-3395"}' AS BLOB)),
  (8, 8, 'mbstyle', CAST('{"version":8,"name":"RBT-JOG-3395","sources":{},"layers":[]}' AS BLOB));

-- === gpkgext_symbol_content: Figure B.16, all five rows; the sprite sheets are placeholders ===
-- id, format and uri are as shown. Of the content the figure shows the size and that it starts with the PNG
-- signature and an IHDR chunk; the pixel size isn't readable. Each sheet is a 1 x 1 transparent PNG here.
-- Sizes in Figure B.16: 27690, 27690, 137121, 137121, 137121 bytes.
INSERT INTO gpkgext_symbol_content (id, format, content, uri) VALUES
  (1, 'image/png', X'89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000B49444154789C6360000200000500017A5EAB3F0000000049454E44AE426082', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-SATELLITE-3395/sprite'),
  (2, 'image/png', X'89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000B49444154789C6360000200000500017A5EAB3F0000000049454E44AE426082', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-JOG-SATELLITE-3395/sprite'),
  (3, 'image/png', X'89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000B49444154789C6360000200000500017A5EAB3F0000000049454E44AE426082', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TLM-3395/sprite'),
  (4, 'image/png', X'89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000B49444154789C6360000200000500017A5EAB3F0000000049454E44AE426082', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-TPC-3395/sprite'),
  (5, 'image/png', X'89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000B49444154789C6360000200000500017A5EAB3F0000000049454E44AE426082', 'https://tileserver-rbt-agc-dev.apps.kubic.dev.ngaxc.net/styles/RBT-JOG-3395/sprite');

-- === gpkgext_symbols: Figure B.18, all nine rows ===
-- The figure shows the same text in symbol, title and uri; description is NULL.
INSERT INTO gpkgext_symbols (id, symbol, title, description, uri) VALUES
  (1, 'aerial-tower-communication', 'aerial-tower-communication', NULL, 'aerial-tower-communication'),
  (2, 'dot-8', 'dot-8', NULL, 'dot-8'),
  (3, 'dot-5', 'dot-5', NULL, 'dot-5'),
  (4, 'dot-4', 'dot-4', NULL, 'dot-4'),
  (5, 'railway-1track', 'railway-1track', NULL, 'railway-1track'),
  (6, 'dot-7', 'dot-7', NULL, 'dot-7'),
  (7, 'circle-dot-9', 'circle-dot-9', NULL, 'circle-dot-9'),
  (8, 'dot-6', 'dot-6', NULL, 'dot-6'),
  (9, 'circle-dot-8', 'circle-dot-8', NULL, 'circle-dot-8');

-- === gpkgext_symbol_images: Figure B.19, all nine rows ===
-- Row 1 agrees with the sprite metadata of Figure B.17 (aerial-tower-communication: 48 x 76 at 65, 0).
INSERT INTO gpkgext_symbol_images (id, symbol_id, content_id, width, height, offset_x, offset_y, pixel_ratio) VALUES
  (1, 1, 1, 48, 76, 65, 0, 1),
  (2, 2, 1, 8, 8, 261, 255, 1),
  (3, 3, 1, 5, 5, 295, 255, 1),
  (4, 4, 1, 4, 4, 300, 255, 1),
  (5, 5, 1, 56, 18, 24, 231, 1),
  (6, 6, 1, 7, 7, 276, 255, 1),
  (7, 7, 1, 9, 9, 252, 255, 1),
  (8, 8, 1, 6, 6, 289, 255, 1),
  (9, 9, 1, 8, 8, 512, 309, 1);

-- === gpkgext_fonts: Figure B.20, all thirteen rows; font and glyphs are placeholders ===
-- id, name, and which of font and glyphs is NULL are as shown. Every glyphs value starts with "PK", the
-- signature of a zip file; each is a zip holding one empty 0-255.pbf here. The three Noto fonts are shown
-- as unprintable bytes followed by "ì½…"; 24-010 (B.1.2.2) says uploaded TrueType fonts "are gzipped before
-- inserting", and each is a gzipped stub TrueType header here.
-- Sizes in Figure B.20: glyphs 117764, 128226, 115541, 124686, 112031, 44047, 138602, 123574, 134411,
-- 121473, 21184053, 20340265, 20300271 bytes; fonts (rows 11 to 13) 31551, 31544, 31578 bytes.
INSERT INTO gpkgext_fonts (id, name, font, glyphs) VALUES
  (1, 'NGATopo_Cn_bld', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (2, 'NGATopo_Cn_ita', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (3, 'NGATopo_Cn_reg', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (4, 'NGATopo_LtCn_ita', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (5, 'NGATopo_LtCn_reg', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (6, 'NGATopo_barcode', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (7, 'NGATopo_bi', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (8, 'NGATopo_bld', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (9, 'NGATopo_ita', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (10, 'NGATopo_reg', NULL, X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (11, 'NotoSansBold', X'1F8B08000000000002FF636064400100BD90405510000000', X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (12, 'NotoSansItalic', X'1F8B08000000000002FF636064400100BD90405510000000', X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000'),
  (13, 'NotoSansRegular', X'1F8B08000000000002FF636064400100BD90405510000000', X'504B030414000000000000007A5800000000000000000000000009000000302D3235352E706266504B0102140014000000000000007A58000000000000000000000000090000000000000000000000800100000000302D3235352E706266504B0506000000000100010037000000270000000000');

-- === gpkgext_semantic_annotations: Figure B.22, all four rows ===
INSERT INTO gpkgext_semantic_annotations (id, type, title, description, uri) VALUES
  (1, 'GeoDataClass', 'physical', 'Physical features as specified by AGC for Releasable Basemap Tiles (RBT)', 'http://www.opengis.net/def/geodataclass/NSG/0/rbt-physical'),
  (2, 'GeoDataClass', 'hillshade', 'Grayscale hillshaded elevation data as specified by AGC for Releasable Basemap Tiles (RBT)', 'http://www.opengis.net/def/geodataclass/NSG/0/rbt-hillshade'),
  (3, 'GeoDataClass', 'cultural', 'Cultural features as specified by AGC for Releasable Basemap Tiles (RBT)', 'http://www.opengis.net/def/geodataclass/NSG/0/rbt-cultural'),
  (4, 'GeoDataClass', 'imagery', 'Global Imagery data as specified by AGC for Releasable Basemap Tiles (RBT)', 'http://www.opengis.net/def/geodataclass/NSG/0/rbt-imagery');

-- === gpkgext_sa_reference: Figure B.23, the rows shown ===
-- The figure shows 26 rows from the middle of the table, without its header row: the column order is taken
-- to be that of 24-049 (table_name, key_column_name, key_value, sa_id). The rows before and after aren't
-- shown, so styles 4 to 8 may have more annotations than these.
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id) VALUES
  ('gpkgext_vt_layers', 'id', 43, 3), ('gpkgext_vt_layers', 'id', 44, 3), ('gpkgext_vt_layers', 'id', 45, 3),
  ('gpkgext_vt_layers', 'id', 46, 3), ('gpkgext_vt_layers', 'id', 47, 3), ('gpkgext_vt_layers', 'id', 48, 3),
  ('gpkgext_vt_layers', 'id', 49, 3), ('gpkgext_vt_layers', 'id', 50, 3), ('gpkgext_vt_layers', 'id', 51, 3),
  ('gpkgext_vt_layers', 'id', 52, 3), ('gpkgext_vt_layers', 'id', 53, 3), ('gpkgext_vt_layers', 'id', 54, 3),
  ('gpkgext_vt_layers', 'id', 55, 3), ('gpkgext_vt_layers', 'id', 56, 3),
  ('gpkg_contents', 'rowid', 4, 4),
  ('gpkgext_styles', 'id', 1, 1), ('gpkgext_styles', 'id', 1, 3), ('gpkgext_styles', 'id', 1, 4),
  ('gpkgext_styles', 'id', 2, 1), ('gpkgext_styles', 'id', 2, 3), ('gpkgext_styles', 'id', 2, 4),
  ('gpkgext_styles', 'id', 3, 1), ('gpkgext_styles', 'id', 3, 2), ('gpkgext_styles', 'id', 3, 3),
  ('gpkgext_styles', 'id', 4, 1), ('gpkgext_styles', 'id', 4, 2);

-- === gpkg_extensions: Figure B.24, all thirteen rows ===
INSERT INTO gpkg_extensions (table_name, column_name, extension_name, definition, scope) VALUES
  ('gpkgext_styles', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_stylesheets', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_symbol_content', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_symbol_images', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_symbols', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_semantic_annotations', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_sa_reference', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_vt_layers', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_vt_fields', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_content_types', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('gpkgext_fonts', NULL, 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('physical', 'tile_data', 'nsg_rbt', 'OGC 24-010', 'read-write'),
  ('cultural', 'tile_data', 'nsg_rbt', 'OGC 24-010', 'read-write');
