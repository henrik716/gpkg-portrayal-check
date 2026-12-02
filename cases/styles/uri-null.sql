-- breaks: nothing the text settles: a style without a uri (the text doesn't call uri optional; the example SQL allows NULL)
-- expect: unspecified /req/geopackage-styling/styles part 1
UPDATE gpkgext_styles SET uri = NULL;
