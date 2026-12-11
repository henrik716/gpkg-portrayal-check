-- breaks: nothing: a geojson source whose data field is the GeoDataClass (and a layer without source-layer)
-- expect: holds /req/geopackage-styling/mapboxgl-style part 2
-- expect: not-applicable /req/geopackage-styling/mapboxgl-style part 3
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(replace(replace(CAST(stylesheet AS TEXT), '"type": "vector"', '"type": "geojson"'),
                                      '"url": "https://example.org/geodataclass/places"',
                                      '"data": "https://example.org/geodataclass/places"'),
                              '"source-layer": "places",', '') AS BLOB)
WHERE format = 'mbstyle';
