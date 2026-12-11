-- breaks: a semantic annotation of the Style type that is associated with two styles
-- expect: differs /req/geopackage-styling/symbol-styles part 3
INSERT INTO gpkgext_styles (id, style, description, uri) VALUES (2, 'second', 'A second style', 'gpkgstyle::https://example.org/geodataclass/places::example::second');
INSERT INTO gpkgext_sa_reference (table_name, key_column_name, key_value, sa_id) VALUES ('gpkgext_styles', 'id', 2, 2);
