-- breaks: a reference whose key column is not an integer column
-- expect: differs /req/geopackage-semantic/sa-reference part 1
UPDATE gpkgext_sa_reference SET key_column_name = 'style' WHERE table_name = 'gpkgext_styles' AND sa_id = 1;
