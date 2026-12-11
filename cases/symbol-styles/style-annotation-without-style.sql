-- breaks: a semantic annotation of the Style type that is associated with no style
-- expect: differs /req/geopackage-styling/symbol-styles part 3
INSERT INTO gpkgext_semantic_annotations (id, type, title, uri) VALUES (3, 'Style', 'A style that is not there', 'https://example.org/style/not-there');
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id) VALUES ('gpkgext_symbols', 'id', 2, 3);
