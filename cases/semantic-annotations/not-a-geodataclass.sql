-- breaks: the annotation the style's source refers to is not of type GeoDataClass
-- expect: differs /req/geopackage-styling/mapboxgl-style part 2
UPDATE gpkgext_semantic_annotations SET type = 'Theme';
