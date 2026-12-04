# Geofabrik data inventory

Generated: `2026-12-04T05:48:20.723914+00:00`

Data source: Geofabrik / OpenStreetMap.
Licence: Open Database License (ODbL) 1.0. Attribution: © OpenStreetMap contributors.

Output GeoPackage: `02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/vigifeu_geofabrik.gpkg`

- Source files processed: 1
- Total source features seen: 10,168,382
- Total output features: 5,025,435

## Layers

| Layer | Features | Geometry types | Invalid/excluded | Duplicates removed | Available |
| --- | --- | --- | --- | --- | --- |
| `settlements` | 15,283 | Point: 15,080, Polygon: 203 | 0 | 15 | yes |
| `healthcare` | 5,656 | MultiPolygon: 1, Point: 3,505, Polygon: 2,150 | 0 | 0 | yes |
| `emergency_services` | 2,361 | Point: 1,282, Polygon: 1,079 | 0 | 0 | yes |
| `forests_vegetation` | 58,206 | MultiPolygon: 135, Polygon: 58,071 | 0 | 0 | yes |
| `roads` | 706,787 | LineString: 706,787 | 0 | 0 | yes |
| `air_transport` | 3,980 | LineString: 3,899, Point: 78, Polygon: 3 | 0 | 1,158 | yes |
| `water_bodies` | 7,250 | MultiPolygon: 6, Polygon: 7,244 | 0 | 1 | yes |
| `waterways` | 47,485 | LineString: 47,485 | 0 | 0 | yes |
| `protected_areas` | 26 | Polygon: 26 | 0 | 0 | yes |
| `buildings` | 4,116,571 | MultiPolygon: 99, Polygon: 4,116,472 | 0 | 6 | yes |
| `landuse_context` | 61,830 | MultiPolygon: 22, Polygon: 61,808 | 0 | 2 | yes |

## Unavailable or empty layers

None.

An empty layer means no matching feature was extracted. It does not prove absence of the real-world feature.

## Retention

- Original raw files remain immutable.
- The processed GeoPackage is deterministic and atomically replaced.
- Timestamped processing manifests preserve provenance of each run.
- Layer metadata files record source, CRS, counts and quality flags.
