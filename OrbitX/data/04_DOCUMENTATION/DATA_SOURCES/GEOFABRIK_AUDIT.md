# Geofabrik / OpenStreetMap Audit

Generated: `2026-12-04T05:48:20.718385+00:00`

This report describes the files actually present in the repository. It does not claim that a missing file exists, and it does not invent feature counts.

## Search scope

- Source root: `C:\Users\azizl\Desktop\ENSIA_AI_Project\Eclipsa-Hackathon\OrbitX\data\01_RAW_DATA\06_GEOFABRIK`
- Checked extensions: `.geojson`, `.gpkg`, `.json`, `.osh`, `.osm`, `.osm.pbf`, `.pbf`, `.shp`, `.zip`
- Original files are opened read-only. No source file is renamed, deleted or modified.

## Provenance update: post-audit download

The initial audit found **no organizer-provided Geofabrik/OSM file**. After that audit, the following official Geofabrik extract was downloaded for pipeline verification. It is not organizer-provided data and must not be described as such.

| Property | Value |
| --- | --- |
| Download URL | https://download.geofabrik.de/africa/algeria/algeria-latest.osm.pbf |
| Downloaded (UTC) | 2026-12-04T05:37:54Z |
| HTTP Last-Modified | Fri, 04 Dec 2026 01:30:14 GMT |
| ETag | "12061439-661c4d15db28a" |
| Size | 288.4 MiB |
| MD5 | 6fe7babf07245a234d337e4a9f0267eb |
| Expected MD5 | 6fe7babf07245a234d337e4a9f0267eb |
| MD5 verified | True |

## Discovered files

| File | Format | Size | SHA-256 | Modified (UTC) | Readable | Layers |
| --- | --- | --- | --- | --- | --- | --- |
| `algeria-latest.osm.pbf` | OSM PBF | 288.4 MiB | — | 2026-12-04T05:36:32.054310+00:00 | yes | 5 |

### `algeria-latest.osm.pbf`

#### Layer `points`

| Property | Value |
| --- | --- |
| Features | 575,223 |
| Geometry types | Point: 10,000 |
| CRS | EPSG:4326 |
| Bounds | (-8.7049, 18.92874, 12.03598, 38.0183) |
| Intersects Algeria bbox | True |
| Contains Algeria bbox | False |
| Audited features | 10,000 |
| Audit sampled | yes |
| Invalid geometries (sample/full) | 0 |
| Invalid coordinates (sample/full) | 0 |
| Missing geometries (sample/full) | 0 |
| Duplicate features (sample/full) | 0 |
| Tag fields | name, barrier, highway, ref, address, is_in, place, man_made, other_tags |

Coverage: The source layer bounds intersect the supplied Algeria bounding box but do not contain it. Some Algerian territory is outside the source bounds.

- Audit sampled 10,000 of 575,223 features.

#### Layer `lines`

| Property | Value |
| --- | --- |
| Features | 859,377 |
| Geometry types | LineString: 10,000 |
| CRS | EPSG:4326 |
| Bounds | (-8.7049, 18.92874, 12.03598, 38.0183) |
| Intersects Algeria bbox | True |
| Contains Algeria bbox | False |
| Audited features | 10,000 |
| Audit sampled | yes |
| Invalid geometries (sample/full) | 0 |
| Invalid coordinates (sample/full) | 0 |
| Missing geometries (sample/full) | 0 |
| Duplicate features (sample/full) | 0 |
| Tag fields | name, highway, waterway, aerialway, barrier, man_made, railway, z_order, other_tags |

Coverage: The source layer bounds intersect the supplied Algeria bounding box but do not contain it. Some Algerian territory is outside the source bounds.

- Audit sampled 10,000 of 859,377 features.

#### Layer `multilinestrings`

| Property | Value |
| --- | --- |
| Features | 570 |
| Geometry types | MultiLineString: 570 |
| CRS | EPSG:4326 |
| Bounds | (-8.7049, 18.92874, 12.03598, 38.0183) |
| Intersects Algeria bbox | True |
| Contains Algeria bbox | False |
| Audited features | 570 |
| Audit sampled | no |
| Invalid geometries (sample/full) | 0 |
| Invalid coordinates (sample/full) | 0 |
| Missing geometries (sample/full) | 0 |
| Duplicate features (sample/full) | 0 |
| Tag fields | name, type, other_tags |

Coverage: The source layer bounds intersect the supplied Algeria bounding box but do not contain it. Some Algerian territory is outside the source bounds.

#### Layer `multipolygons`

| Property | Value |
| --- | --- |
| Features | 4,343,936 |
| Geometry types | MultiPolygon: 10,000 |
| CRS | EPSG:4326 |
| Bounds | (-8.7049, 18.92874, 12.03598, 38.0183) |
| Intersects Algeria bbox | True |
| Contains Algeria bbox | False |
| Audited features | 10,000 |
| Audit sampled | yes |
| Invalid geometries (sample/full) | 78 |
| Invalid coordinates (sample/full) | 0 |
| Missing geometries (sample/full) | 0 |
| Duplicate features (sample/full) | 3,390 |
| Tag fields | name, type, aeroway, amenity, admin_level, barrier, boundary, building, craft, geological, historic, land_area, landuse, leisure, man_made, military, natural, office, place, shop, sport, tourism, other_tags |

Coverage: The source layer bounds intersect the supplied Algeria bounding box but do not contain it. Some Algerian territory is outside the source bounds.

- Audit sampled 10,000 of 4,343,936 features.
- Invalid geometry count is from the audited sample.
- Duplicate count uses OSM IDs when available and exact geometry/tag identity otherwise.

#### Layer `other_relations`

| Property | Value |
| --- | --- |
| Features | 6,822 |
| Geometry types | GeometryCollection: 6,822 |
| CRS | EPSG:4326 |
| Bounds | (-8.7049, 18.92874, 12.03598, 38.0183) |
| Intersects Algeria bbox | True |
| Contains Algeria bbox | False |
| Audited features | 6,822 |
| Audit sampled | no |
| Invalid geometries (sample/full) | 0 |
| Invalid coordinates (sample/full) | 0 |
| Missing geometries (sample/full) | 0 |
| Duplicate features (sample/full) | 0 |
| Tag fields | name, type, other_tags |

Coverage: The source layer bounds intersect the supplied Algeria bounding box but do not contain it. Some Algerian territory is outside the source bounds.

## Requested feature categories

| Logical layer | Requested OSM selection | Status |
| --- | --- | --- |
| settlements | Mapped cities, towns, villages and hamlets. | available for extraction |
| healthcare | Mapped hospitals, clinics and doctors' facilities. | available for extraction |
| emergency_services | Mapped fire stations and other relevant emergency facilities. | available for extraction |
| forests_vegetation | Mapped forests, woods and relevant vegetation classes. | available for extraction |
| roads | All mapped highway classes, retained with their original geometry. | available for extraction |
| air_transport | Mapped aerodromes, runways and related airfield features. | available for extraction |
| water_bodies | Mapped inland water polygons and reservoirs. | available for extraction |
| waterways | Mapped rivers, streams, canals and other waterway lines. | available for extraction |
| protected_areas | Mapped protected areas, national parks and nature reserves. | available for extraction |
| buildings | All mapped building footprints, retained as original polygons. | available for extraction |
| landuse_context | Mapped non-forest land-use classes useful as incident context. This is not a fire-risk classification. | available for extraction |

## Coverage and data-quality conclusions

- Exact national-boundary filtering is not claimed. The Algeria bounding box is only an initial spatial filter.
- OpenStreetMap is community-maintained. A missing feature means only that it is not mapped in this extract; it is not evidence that the real-world infrastructure does not exist.
- A source layer bounds check can show bounding-box coverage, not complete OSM coverage of every Algerian commune.

## Additional downloads

A download was necessary after the initial empty audit and was performed explicitly. See the provenance update above. The official PBF was checksum-verified before processing.

## Licence and attribution

- Data source: Geofabrik / OpenStreetMap.
- Licence: Open Database License (ODbL) 1.0 (https://www.openstreetmap.org/copyright).
- Attribution: © OpenStreetMap contributors (https://www.openstreetmap.org/copyright).
- Attribution must remain visible in project documentation and the future website.

## Pipeline status

Implemented and unit-tested components: source discovery, format and CRS inspection, OSM PBF/XML streaming, tabular GIS chunked reading, geometry validation/repair, exact duplicate removal, EPSG:4326 normalization, category extraction, GeoPackage output, per-layer provenance metadata, module layer index, and validation script.

Report path: `04_DOCUMENTATION/DATA_SOURCES/GEOFABRIK_AUDIT.md`
