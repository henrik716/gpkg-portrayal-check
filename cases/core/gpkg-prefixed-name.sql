-- breaks: the portrayal tables registered under a gpkg_ name, which GDAL rejects until it knows the name
-- expect: differs GeoPackage 1.4 Req 62
UPDATE gpkg_extensions SET extension_name = 'gpkg_portrayal' WHERE extension_name = 'draft_portrayal';
