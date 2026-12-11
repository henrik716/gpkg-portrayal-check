-- breaks: there is no gpkgext_symbols table, though gpkgext_symbol_images refers to it
-- expect: differs GeoPackage 1.4 Req 7  (GDAL: the declared FOREIGN KEY is violated)
-- expect: differs /req/geopackage-styling/symbols part 1
-- expect: differs /req/geopackage-styling/symbol-images part 1
DROP TABLE gpkgext_symbols;
DELETE FROM gpkg_extensions WHERE table_name = 'gpkgext_symbols';
DELETE FROM gpkgext_sa_reference WHERE table_name = 'gpkgext_symbols';
