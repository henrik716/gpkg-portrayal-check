-- breaks: a geojson source whose data field is a GeoDataClass that no semantic annotation associates with data
-- expect: differs /req/geopackage-styling/mapboxgl-style part 2
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(replace(replace(CAST(stylesheet AS TEXT), '"type": "vector"', '"type": "geojson"'),
                                      '"url": "https://example.org/geodataclass/places"',
                                      '"data": "https://example.org/geodataclass/elsewhere"'),
                              '"source-layer": "places",', '') AS BLOB)
WHERE format = 'mbstyle';
