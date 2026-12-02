-- breaks: gpkgext_styles has no uri column
-- expect: differs /req/geopackage-styling/styles part 1
CREATE TABLE styles_without_uri (id INTEGER PRIMARY KEY, style TEXT NOT NULL, description TEXT);
INSERT INTO styles_without_uri SELECT id, style, description FROM gpkgext_styles;
DROP TABLE gpkgext_styles;
ALTER TABLE styles_without_uri RENAME TO gpkgext_styles;
