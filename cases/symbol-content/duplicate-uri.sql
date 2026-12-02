-- breaks: two content entries with the same uri (the text: "to uniquely reference a specific content entry")
-- expect: differs /req/geopackage-styling/symbol-content part 1
UPDATE gpkgext_symbol_content SET uri = 'sprites/default' WHERE format = 'image/svg+xml';
