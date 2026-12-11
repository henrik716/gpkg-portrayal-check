-- breaks: nothing: the style has its own symbol named square, next to the shared one (the lookup prefers the style's own)
-- expect: holds /req/geopackage-styling/symbol-styles part 5
-- expect: holds /req/geopackage-styling/symbol-styles part 4
INSERT INTO gpkgext_symbols (id, uri, symbol, title) VALUES (3, 'gpkgsym::https://example.org/geodataclass/places::example::default::square-own', 'square', 'Square of this style');
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id) VALUES ('gpkgext_symbols', 'id', 3, 2);
