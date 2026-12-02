-- breaks: a sprite entry (with an offset) without a width
-- expect: differs /req/geopackage-styling/symbol-images part 1
UPDATE gpkgext_symbol_images SET width = NULL WHERE offset_x = 8;
