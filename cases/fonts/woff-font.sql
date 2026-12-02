-- breaks: a WOFF font, which is neither TrueType nor OpenType
-- expect: differs /req/geopackage-styling/fonts part 1
UPDATE gpkgext_fonts SET font = X'774F464600000000000000000000000000';
