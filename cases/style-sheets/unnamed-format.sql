-- breaks: nothing the text settles: a format value the text doesn't name (and then there is no Mapbox GL style)
-- expect: unspecified /req/geopackage-styling/style-sheets part 1
-- expect: not-applicable /req/geopackage-styling/mapboxgl-style
UPDATE gpkgext_stylesheets SET format = 'cscss';
