# Geofabrik processed layer dictionary

Data source: Geofabrik / OpenStreetMap. Licence: Open Database License (ODbL) 1.0. Attribution: © OpenStreetMap contributors.

## Output layers

| Layer | Description | Target modules | Geometry families |
| --- | --- | --- | --- |
| `settlements` | Mapped cities, towns, villages and hamlets. | P01, P02, P05 | polygon, point |
| `healthcare` | Mapped hospitals, clinics and doctors' facilities. | P02 | polygon, point |
| `emergency_services` | Mapped fire stations and other relevant emergency facilities. | P02 | polygon, point |
| `forests_vegetation` | Mapped forests, woods and relevant vegetation classes. | P01, P02, P04, P05 | polygon |
| `roads` | All mapped highway classes, retained with their original geometry. | P02, P04, P05 | line |
| `air_transport` | Mapped aerodromes, runways and related airfield features. | P04, P05 | polygon, point, line |
| `water_bodies` | Mapped inland water polygons and reservoirs. | P02, P04, P05 | polygon |
| `waterways` | Mapped rivers, streams, canals and other waterway lines. | P05 | line |
| `protected_areas` | Mapped protected areas, national parks and nature reserves. | P02, P04, P05 | polygon |
| `buildings` | All mapped building footprints, retained as original polygons. | P02, P04, P05 | polygon |
| `landuse_context` | Mapped non-forest land-use classes useful as incident context. This is not a fire-risk classification. | P01, P02, P05 | polygon |

All layers use EPSG:4326 longitude/latitude. Original Point, LineString, Polygon and MultiPolygon geometry is preserved. Mixed geometry families may share one GeoPackage layer with GeoPackage geometry type `Unknown`.

## Common attributes

| Field | Meaning |
| --- | --- |
| category | Logical extraction category |
| osm_type | node, way or relation |
| osm_id | Original OSM object ID |
| osm_way_id | Original OSM way ID when available |
| name | Mapped name |
| place / amenity / landuse / natural / highway / aeroway / waterway / boundary / leisure / building | Selected normalized OSM tag value |
| fclass | Geofabrik free-extract feature class when present |
| protect_class / protection_title | Protected-area metadata when present |
| geometry_type | Shapely geometry type |
| geometry_repaired | True when make_valid changed the geometry |
| algeria_bbox_intersects | Whether the geometry intersects the supplied Algeria bbox |
| source_layer | Original layer or OSM object stream |
| source_file | Relative source filename |
| source_crs | Original CRS before EPSG:4326 normalization |
| source_date | Source file modification timestamp, if known |
| osm_tags | Complete preserved source tags as JSON text |
| data_source | Geofabrik / OpenStreetMap |
| processed_at_utc | Processing timestamp |
| attribution | © OpenStreetMap contributors |

## Module mapping

| Module | Shared layers | Note |
| --- | --- | --- |
| P01_FIREFINGERPRINT | forests_vegetation, settlements, landuse_context | Forest, vegetation, settlement and land-use context supports incident classification. It does not independently confirm a wildfire. |
| P02_FIREFUTURE | settlements, healthcare, emergency_services, roads, forests_vegetation, protected_areas, water_bodies, buildings | Settlements, healthcare, roads, forests, protected areas and other mapped assets are exposure context, not a validated threat assessment. |
| P04_DRONE_GUARDIAN | roads, air_transport, buildings, water_bodies, protected_areas, forests_vegetation | Roads and mapped airfields are geographical context only. An airport or open mapped area is not an authorised UAV launch site, and this pipeline does not perform flight authorisation. |
| P05_SMARTSWEEP | settlements, roads, water_bodies, waterways, forests_vegetation, protected_areas, air_transport | Geographical context can inform reconnaissance planning. The existing coverage-planning algorithm is deliberately not modified. |

## Important interpretation rules

- The Algeria bounding box is an initial spatial filter only. It does not prove that a feature lies inside Algeria's exact national boundary.
- OpenStreetMap is community-maintained. A missing feature means only that it is not mapped in this extract; it is not evidence that the real-world infrastructure does not exist.
- A mapped airfield is not an authorised UAV launch site.
- Forest and vegetation layers are context, not a fire-risk model.
- OSM data is community-maintained and may have positional or attribute error.
