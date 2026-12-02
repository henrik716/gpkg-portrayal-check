-- breaks: PNG content whose format says image/jpeg
-- expect: differs /req/geopackage-styling/symbol-content part 1
UPDATE gpkgext_symbol_content SET format = 'image/jpeg' WHERE format = 'image/png';
