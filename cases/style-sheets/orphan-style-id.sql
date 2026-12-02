-- breaks: a style sheet whose style_id is not a style
-- expect: differs GeoPackage 1.4 Req 7  (GDAL: the declared FOREIGN KEY is violated)
-- expect: differs /req/geopackage-styling/style-sheets part 1
UPDATE gpkgext_stylesheets SET style_id = 99;
