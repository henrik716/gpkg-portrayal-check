# Vendored code

## validate_gpkg.py

GDAL's GeoPackage validator, by Even Rouault, MIT licence (see the header of the file). It is copied unchanged; `gpkg_portrayal.validate` runs it for the core GeoPackage checks.

- Source: [OSGeo/gdal `swig/python/gdal-utils/osgeo_utils/samples/validate_gpkg.py`](https://github.com/OSGeo/gdal/blob/472a051a522a7088ee2bf4b5b1f3ca2023c4e423/swig/python/gdal-utils/osgeo_utils/samples/validate_gpkg.py)
- Commit: `472a051a522a7088ee2bf4b5b1f3ca2023c4e423` (2026-03-26, "Add 'gdal driver gpkg validate'"), the last commit to change the file as of 2026-12-02
- SHA-256 of the file: `fcfddfab1383da4361e7bc54a8e5a8c2b539289ed39c570d128b3c0c05a25848` (kept byte for byte: `.gitattributes` marks it `-text`)

It uses only the standard library. The GDAL Python bindings (`osgeo`) are optional: without them it skips parsing geometry WKB and the tile content of gridded coverages, and `gpkg_portrayal.validate` reports that as not checked.

To update: download the file at a newer commit, replace it, and update the commit, date and checksum above.
