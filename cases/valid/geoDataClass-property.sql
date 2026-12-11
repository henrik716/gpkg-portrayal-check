-- breaks: nothing: a vector source whose url is a TileJSON document and whose geoDataClass property names the GeoDataClass
-- expect: holds /req/geopackage-styling/mapboxgl-style part 2
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(CAST(stylesheet AS TEXT), '"url": "https://example.org/geodataclass/places"',
                              '"url": "https://example.org/tiles/places.json", "geoDataClass": "https://example.org/geodataclass/places"') AS BLOB)
WHERE format = 'mbstyle';
