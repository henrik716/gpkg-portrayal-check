-- breaks: a font that is a gzipped HTML page (the web page around a .ttf file, saved instead of the file), as in an RBT GeoPackage from the 2024 sprint
-- expect: differs /req/geopackage-styling/fonts part 1
UPDATE gpkgext_fonts SET font = X'1F8B08000000000002FFB35174F1770E890C7055C828C9CDB1B38192A98929763625992539A9767EF925F9C18979C5BA4EF939297A2525690A89250AB989C525A94536FA102536FA100D49F92995400E94021B0500BA3CF9A460000000';
