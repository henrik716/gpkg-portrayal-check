-- breaks: two symbols named marker associated with the same Style annotation
-- expect: differs /req/geopackage-styling/symbol-styles part 5
INSERT INTO gpkgext_symbols (id, uri, symbol, title) VALUES (3, 'gpkgsym::https://example.org/geodataclass/places::example::default::marker-2', 'marker', 'Marker again');
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id) VALUES ('gpkgext_symbols', 'id', 3, 2);
