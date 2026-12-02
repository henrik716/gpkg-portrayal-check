-- breaks: a style sheet stored as TEXT, not as a BLOB
-- expect: differs /req/geopackage-styling/style-sheets part 1
UPDATE gpkgext_stylesheets SET stylesheet = CAST(stylesheet AS TEXT);
