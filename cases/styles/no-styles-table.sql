-- breaks: there is no gpkgext_styles table, though gpkgext_stylesheets refers to it
-- expect: differs GeoPackage 1.4 Req 7  (GDAL: the declared FOREIGN KEY is violated)
-- expect: differs /req/geopackage-styling/styles part 1
-- expect: differs /req/geopackage-styling/style-sheets part 1
DROP TABLE gpkgext_styles;
DELETE FROM gpkg_extensions WHERE table_name = 'gpkgext_styles';
DELETE FROM gpkgext_sa_reference WHERE table_name = 'gpkgext_styles';
