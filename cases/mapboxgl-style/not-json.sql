-- breaks: an mbstyle style sheet that is not JSON
-- expect: differs /req/geopackage-styling/mapboxgl-style part 1
UPDATE gpkgext_stylesheets SET stylesheet = CAST('{"version": 8' AS BLOB) WHERE format = 'mbstyle';
