-- breaks: an extension table without a row in gpkg_extensions
-- expect: differs GeoPackage 1.4 Req 59
DELETE FROM gpkg_extensions WHERE table_name = 'gpkgext_fonts';
