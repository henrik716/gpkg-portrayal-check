-- breaks: nothing the text rules out: a symbol associated with the Style annotation through its rowid, not `id` (the text allows any key column; the informative view reads only `id`)
-- expect: unspecified /req/geopackage-styling/symbol-styles part 1
UPDATE gpkgext_sa_reference SET key_column_name = 'rowid' WHERE table_name = 'gpkgext_symbols';
