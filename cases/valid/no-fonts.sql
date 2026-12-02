-- breaks: nothing: a GeoPackage without fonts (/fonts begins "If included")
-- expect: not-applicable /req/geopackage-styling/fonts part 1
DROP TABLE gpkgext_fonts;
DELETE FROM gpkg_extensions WHERE table_name = 'gpkgext_fonts';
