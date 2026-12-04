# Geofabrik / OpenStreetMap source

## Role in VIGIFEU DZ

Geofabrik publishes OpenStreetMap-derived extracts. This project uses them as
static geographical context for P01, P02, P04 and P05. They are not a wildfire
detection feed and do not replace NASA FIRMS or NASA EONET.

## Source

- Provider: Geofabrik GmbH
- Source page: <https://download.geofabrik.de/africa/algeria.html>
- Expected Algeria extract:
  <https://download.geofabrik.de/africa/algeria/algeria-latest.osm.pbf>
- Data source: Geofabrik / OpenStreetMap
- Licence: Open Database License (ODbL) 1.0
- Licence text: https://www.openstreetmap.org/copyright
- Required attribution: **© OpenStreetMap contributors**

## Raw-data location

Place supplied or downloaded source files under:

```text
data/01_RAW_DATA/06_GEOFABRIK/
```

Source files are immutable. Do not rename, overwrite or edit organizer files.
The pipeline reads `.osm.pbf`, `.osm`, `.gpkg`, `.shp` and `.geojson` files.
ZIP archives must be extracted first.

## Processed-data location

```text
data/02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/
├── vigifeu_geofabrik.gpkg
└── metadata/
    ├── layers/
    ├── latest_manifest.json
    ├── module_layer_index.json
    └── processing_manifest_*.json
```

One shared GeoPackage is used deliberately. Modules reference its layers rather
than creating duplicate copies.

## Commands

```powershell
python scripts/audit_geofabrik.py
python scripts/process_geofabrik.py
python scripts/validate_geofabrik.py
python -m pytest intelligence/geofabrik/tests -q
```

## Limitations

- The Algeria bounding box is an initial spatial filter only. It does not prove that a feature lies inside Algeria's exact national boundary.
- OpenStreetMap is community-maintained. A missing feature means only that it is not mapped in this extract; it is not evidence that the real-world infrastructure does not exist.
- An airport, road or open mapped area is not an authorised UAV launch site.
- Exact national-boundary filtering is not implemented because no verified
  Algerian boundary dataset was supplied.
- OSM tags describe mapped objects, not operational status.
