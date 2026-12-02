-- breaks: image/svg+xml content that is not SVG
-- expect: differs /req/geopackage-styling/symbol-content part 1
UPDATE gpkgext_symbol_content SET content = CAST('<html></html>' AS BLOB) WHERE format = 'image/svg+xml';
