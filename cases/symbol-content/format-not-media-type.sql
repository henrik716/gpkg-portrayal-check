-- breaks: a format that is not a media type
-- expect: differs /req/geopackage-styling/symbol-content part 1
UPDATE gpkgext_symbol_content SET format = 'png' WHERE format = 'image/png';
