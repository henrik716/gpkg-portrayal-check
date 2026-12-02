-- breaks: a font entry with neither font nor glyphs
-- expect: differs /req/geopackage-styling/fonts part 2
UPDATE gpkgext_fonts SET font = NULL, glyphs = NULL;
