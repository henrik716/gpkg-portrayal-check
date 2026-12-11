-- breaks: a style associated with two semantic annotations of the Style type
-- expect: differs /req/geopackage-styling/symbol-styles part 2
INSERT INTO gpkgext_semantic_annotations (id, type, title, uri) VALUES (3, 'Style', 'Default style again', 'https://example.org/style/default-again');
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id) VALUES ('gpkgext_styles', 'id', 1, 3);
