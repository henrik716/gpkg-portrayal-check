-- breaks: nothing the text settles: a sprite that matches no gpkgext_symbol_content.uri (suggested only by an "e.g.")
-- expect: unspecified /req/geopackage-styling/mapboxgl-style
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(CAST(stylesheet AS TEXT), '"sprite": "sprites/default"', '"sprite": "sprites/elsewhere"') AS BLOB)
WHERE format = 'mbstyle';
