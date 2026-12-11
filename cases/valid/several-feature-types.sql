-- breaks: nothing: the GeoDataClass annotates two features tables and the layer sets source-layer
-- expect: holds /req/geopackage-styling/mapboxgl-style part 3
-- expect: holds /req/geopackage-styling/mapboxgl-style part 4
CREATE TABLE roads (fid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, geom LINESTRING, name TEXT);
INSERT INTO gpkg_contents (table_name, data_type, identifier, srs_id) VALUES ('roads', 'features', 'roads', 4326);
INSERT INTO gpkg_geometry_columns VALUES ('roads', 'geom', 'LINESTRING', 4326, 0, 0);
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id)
SELECT 'gpkg_contents', 'rowid', rowid, 1 FROM gpkg_contents WHERE table_name = 'roads';
