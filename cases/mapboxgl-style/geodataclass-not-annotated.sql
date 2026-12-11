-- breaks: a vector source whose geoDataClass property is a GeoDataClass that no semantic annotation associates with data (its url, a TileJSON document, isn't looked at)
-- expect: differs /req/geopackage-styling/mapboxgl-style part 2
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(CAST(stylesheet AS TEXT), '"url": "https://example.org/geodataclass/places"',
                              '"url": "https://example.org/geodataclass/places", "geoDataClass": "https://example.org/geodataclass/elsewhere"') AS BLOB)
WHERE format = 'mbstyle';
