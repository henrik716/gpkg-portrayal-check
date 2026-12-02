-- breaks: a style uri that is not a URI
-- expect: differs /req/geopackage-styling/styles part 1
UPDATE gpkgext_styles SET uri = 'default style';
