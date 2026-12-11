-- breaks: a reference to a style row that doesn't exist
-- expect: differs /req/geopackage-semantic/sa-reference part 1
UPDATE gpkgext_sa_reference SET key_value = 99 WHERE table_name = 'gpkgext_styles' AND sa_id = 1;
