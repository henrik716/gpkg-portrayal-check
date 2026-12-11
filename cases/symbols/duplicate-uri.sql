-- breaks: two symbols with the same uri (the table is rebuilt without the example SQL's UNIQUE constraint, which would refuse it)
-- expect: differs /req/geopackage-styling/symbols part 2
-- expect: differs /rec/geopackage-styling/symbol-uris part 2 (the recommendation asks the same)
CREATE TABLE gpkgext_symbols_new (
   id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
   uri TEXT,
   symbol TEXT NOT NULL,
   title TEXT NOT NULL,
   description TEXT
);
INSERT INTO gpkgext_symbols_new SELECT id, uri, symbol, title, description FROM gpkgext_symbols;
DROP TABLE gpkgext_symbols;
ALTER TABLE gpkgext_symbols_new RENAME TO gpkgext_symbols;
UPDATE gpkgext_symbols SET uri = (SELECT uri FROM gpkgext_symbols WHERE id = 1) WHERE id = 2;
