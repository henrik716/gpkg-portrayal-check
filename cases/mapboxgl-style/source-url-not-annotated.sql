-- breaks: a source url that no semantic annotation associates with data in the GeoPackage
-- expect: differs /req/geopackage-styling/mapboxgl-style part 2
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(CAST(stylesheet AS TEXT), '"url": "https://example.org/geodataclass/places"',
                              '"url": "https://example.org/geodataclass/elsewhere"') AS BLOB)
WHERE format = 'mbstyle';
