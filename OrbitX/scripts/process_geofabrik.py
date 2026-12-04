"""Extract and store Geofabrik/OpenStreetMap context layers.

Usage:
    python scripts/process_geofabrik.py
    python scripts/process_geofabrik.py --category settlements --category roads
    python scripts/process_geofabrik.py --algeria-only
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.geofabrik.categories import CATEGORY_KEYS  # noqa: E402
from intelligence.geofabrik.service import GeofabrikService  # noqa: E402
from intelligence.geofabrik.settings import GeofabrikConfig  # noqa: E402


def build_config(args: argparse.Namespace) -> GeofabrikConfig:
    config = GeofabrikConfig.from_env()
    values: dict[str, object] = {}
    if args.data_root:
        values["data_root"] = Path(args.data_root).expanduser().resolve()
    if args.source_root:
        values["source_root"] = Path(args.source_root).expanduser().resolve()
    if args.processed_root:
        values["processed_root"] = Path(args.processed_root).expanduser().resolve()
    if args.documentation_root:
        values["documentation_root"] = (
            Path(args.documentation_root).expanduser().resolve()
        )
    if args.chunk_size:
        values["chunk_size"] = args.chunk_size
    if args.sample_limit:
        values["audit_sample_limit"] = args.sample_limit
    return replace(config, **values)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", help="Directory containing Geofabrik files")
    parser.add_argument("--data-root", help="Project data root")
    parser.add_argument("--processed-root", help="Processed Geofabrik output root")
    parser.add_argument("--documentation-root", help="Documentation root")
    parser.add_argument("--chunk-size", type=int, help="Streaming/write batch size")
    parser.add_argument(
        "--sample-limit",
        type=int,
        default=None,
        help="Maximum features sampled per layer for the audit",
    )
    parser.add_argument(
        "--category",
        action="append",
        choices=CATEGORY_KEYS,
        help="Extract only this category (repeatable; default: all)",
    )
    parser.add_argument(
        "--algeria-only",
        action="store_true",
        help="Apply the supplied Algeria bbox as a local spatial filter",
    )
    parser.add_argument(
        "--no-hash",
        action="store_true",
        help="Skip source SHA-256 hashing (not recommended)",
    )
    parser.add_argument(
        "--no-docs",
        action="store_true",
        help="Skip source/dictionary/inventory Markdown updates",
    )
    args = parser.parse_args()

    service = GeofabrikService(build_config(args))
    result = service.process(
        categories=args.category,
        algeria_only=args.algeria_only,
        calculate_hash=not args.no_hash,
        write_documentation=not args.no_docs,
    )

    print("Geofabrik / OpenStreetMap processing")
    print(f"Source files: {len(result.source_files)}")
    print(f"Output GeoPackage: {service.store.gpkg_path}")
    print(f"GeoPackage exists: {service.store.gpkg_path.exists()}")
    print(f"Input features seen: {result.total_input_features:,}")
    print(f"Output features: {result.total_output_features:,}")
    for layer in result.layers:
        state = "available" if layer.available else "empty/unavailable"
        print(
            f"- {layer.layer_name}: {layer.output_features:,} features "
            f"({state}); invalid={layer.invalid_or_excluded:,}; "
            f"duplicates={layer.duplicates_removed:,}; "
            f"spatial-filtered={layer.spatial_filtered_out:,}"
        )
    print(f"Manifest: {service.store.data_root / result.manifest_path}")
    print(f"Audit report: {service.store.audit_report_path}")
    if result.unavailable_categories:
        print("Unavailable/empty layers: " + ", ".join(result.unavailable_categories))
    if result.total_output_features == 0:
        print(
            "No features were extracted. This is a valid zero-result outcome; "
            "no data was invented."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
