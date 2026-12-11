-- breaks: two symbols named square, neither associated with a Style annotation
-- expect: differs /req/geopackage-styling/symbol-styles part 5
INSERT INTO gpkgext_symbols (id, uri, symbol, title) VALUES (3, 'gpkgsym::https://example.org/geodataclass/places::multiple::square-2', 'square', 'Square again');
