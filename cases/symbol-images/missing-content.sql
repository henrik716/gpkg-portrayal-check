-- breaks: an image whose content_id is not a content entry
-- expect: differs GeoPackage 1.4 Req 7  (GDAL: the declared FOREIGN KEY is violated)
-- expect: differs /req/geopackage-styling/symbol-images part 1
UPDATE gpkgext_symbol_images SET content_id = 99 WHERE id = 1;
