-- breaks: a sprite rectangle that reaches past the right edge of its 16 x 8 sheet
-- expect: differs /req/geopackage-styling/symbol-images part 1
UPDATE gpkgext_symbol_images SET offset_x = 12 WHERE offset_x = 8;
