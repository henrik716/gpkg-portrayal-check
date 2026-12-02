-- breaks: glyphs that are not a zip file
-- expect: differs /req/geopackage-styling/fonts part 1
UPDATE gpkgext_fonts SET glyphs = X'00';
