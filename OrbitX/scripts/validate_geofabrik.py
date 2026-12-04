"""Display available processed Geofabrik layers and validate the GeoPackage.

Usage:
    python scripts/validate_geofabrik.py
    python scripts/validate_geofabrik.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import pyogrio

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.geofabrik.geometry import (  # noqa: E402
    bounds_contain_algeria_bbox,
    bounds_intersect_algeria,
)
from intelligence.geofabrik.service import GeofabrikService  # noqa: E402
from intelligence.geofabrik.settings import GeofabrikConfig  # noqa: E402


def build_config(args: argparse.Namespace) -> GeofabrikConfig:
    config = GeofabrikConfig.from_env()
    values: dict[str, object] = {}
    if args.data_root:
        values["data_root"] = Path(args.data_root).expanduser().resolve()
    if args.processed_root:
        values["processed_root"] = Path(args.processed_root).expanduser().resolve()
    if args.output:
        values["output_filename"] = Path(args.output).name
        values["processed_root"] = Path(args.output).expanduser().resolve().parent
    return replace(config, **values)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", help="Project data root")
    parser.add_argument("--processed-root", help="Processed Geofabrik root")
    parser.add_argument("--output", help="Explicit GeoPackage path")
    parser.add_argument(
        "--sample-limit",
        type=int,
        default=1000,
        help="Features sampled per layer for geometry-type display",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON only")
    args = parser.parse_args()

    service = GeofabrikService(build_config(args))
    path = service.store.gpkg_path
    if not path.exists():
        payload = {
            "output_gpkg": service.store.relative_path(path),
            "exists": False,
            "message": "Processed GeoPackage does not exist.",
        }
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(payload["message"])
            print(f"Expected path: {path}")
        return 1

    layers: list[dict[str, object]] = []
    geometry_types_by_layer: dict[str, dict[str, int]] = {}
    for layer_name, _ in pyogrio.list_layers(path):
        layer_name = str(layer_name)
        info = pyogrio.read_info(
            path,
            layer=layer_name,
            force_feature_count=True,
            force_total_bounds=True,
        )
        sample = pyogrio.read_dataframe(
            path,
            layer=layer_name,
            max_features=args.sample_limit,
        )
        counts: dict[str, int] = {}
        for geometry in sample.geometry:
            if geometry is None:
                continue
            key = geometry.geom_type
            counts[key] = counts.get(key, 0) + 1
        geometry_types_by_layer[layer_name] = counts
        bounds = info.get("total_bounds")
        bounds_tuple = (
            tuple(float(value) for value in bounds)
            if bounds is not None and len(bounds) == 4
            else None
        )
        layers.append(
            {
                "layer": layer_name,
                "feature_count": int(info.get("features") or 0),
                "geometry_types": counts,
                "crs": str(info.get("crs")) if info.get("crs") else None,
                "total_bounds": list(bounds_tuple) if bounds_tuple else None,
                "intersects_algeria_bbox": (
                    bounds_intersect_algeria(bounds_tuple)
                    if bounds_tuple
                    else None
                ),
                "contains_algeria_bbox": (
                    bounds_contain_algeria_bbox(bounds_tuple)
                    if bounds_tuple
                    else None
                ),
                "fields": [str(field) for field in info.get("fields", [])],
            }
        )

    metadata_root = service.store.metadata_root
    payload = {
        "output_gpkg": service.store.relative_path(path),
        "exists": True,
        "layer_count": len(layers),
        "total_features": sum(int(layer["feature_count"]) for layer in layers),
        "layers": layers,
        "metadata": {
            "manifest": service.store.relative_path(
                metadata_root / "latest_manifest.json"
            ),
            "module_index": service.store.relative_path(
                metadata_root / "module_layer_index.json"
            ),
            "layer_metadata_directory": service.store.relative_path(
                service.store.layer_metadata_root
            ),
        },
        "notes": [
            "Geometry-type counts are sampled.",
            "Bounding-box coverage is not exact national-boundary coverage.",
            "Missing OSM features are not proof of real-world absence.",
        ],
    }

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print("Geofabrik processed-layer validation")
    print(f"GeoPackage: {path}")
    print(f"Layers: {len(layers)}")
    print(f"Total features: {payload['total_features']:,}")
    for layer in layers:
        print()
        print(f"Layer: {layer['layer']}")
        print(f"  Features: {layer['feature_count']:,}")
        print(
            "  Geometry types: "
            + (
                ", ".join(
                    f"{key}: {value:,}"
                    for key, value in geometry_types_by_layer[
                        str(layer["layer"])
                    ].items()
                )
                or "none"
            )
        )
        print(f"  CRS: {layer['crs']}")
        print(f"  Bounds: {layer['total_bounds']}")
        print(f"  Intersects Algeria bbox: {layer['intersects_algeria_bbox']}")
        print(f"  Contains Algeria bbox: {layer['contains_algeria_bbox']}")
    print()
    print(f"Manifest: {metadata_root / 'latest_manifest.json'}")
    print(f"Module index: {metadata_root / 'module_layer_index.json'}")
    print(f"Layer metadata: {service.store.layer_metadata_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
