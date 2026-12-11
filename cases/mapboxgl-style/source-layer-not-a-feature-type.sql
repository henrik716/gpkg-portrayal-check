-- breaks: a layer whose source-layer is not a feature type of the GeoDataClass of its source (the GeoDataClass annotates the features table `places`)
-- expect: differs /req/geopackage-styling/mapboxgl-style part 3
UPDATE gpkgext_stylesheets
SET stylesheet = CAST(replace(CAST(stylesheet AS TEXT), '"source-layer": "places"', '"source-layer": "roads"') AS BLOB)
WHERE format = 'mbstyle';
