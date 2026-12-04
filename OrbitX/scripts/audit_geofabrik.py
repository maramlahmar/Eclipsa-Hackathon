"""Audit organizer-provided Geofabrik/OpenStreetMap files without modifying them.

Usage:
    python scripts/audit_geofabrik.py
    python scripts/audit_geofabrik.py --source-root path/to/geofabrik
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.geofabrik.service import GeofabrikService  # noqa: E402
from intelligence.geofabrik.settings import GeofabrikConfig  # noqa: E402
from intelligence.geofabrik.sources import discover_source_files  # noqa: E402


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
    parser.add_argument("--chunk-size", type=int, help="Tabular read chunk size")
    parser.add_argument(
        "--sample-limit",
        type=int,
        default=None,
        help="Maximum features sampled per layer for quality checks",
    )
    parser.add_argument(
        "--no-hash",
        action="store_true",
        help="Skip SHA-256 hashing (not recommended for provenance)",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Do not write the Markdown audit report",
    )
    args = parser.parse_args()

    service = GeofabrikService(build_config(args))
    sources = discover_source_files(service.store.source_root)
    audit = service.audit(
        calculate_hash=not args.no_hash,
        write_report=not args.no_write,
    )

    print("Geofabrik / OpenStreetMap audit")
    print(f"Source root: {audit.source_root}")
    print(f"Discovered files: {audit.total_files}")
    print(f"Readable layers: {audit.total_layers}")
    print(f"No files found: {audit.no_files_found}")
    for source in audit.source_files:
        print(
            f"- {source.relative_path} | {source.format} | "
            f"{source.size_bytes:,} bytes | readable={source.readable}"
        )
        for layer in source.layers:
            print(
                f"    layer={layer.layer_name} features={layer.feature_count:,} "
                f"crs={layer.crs} sampled={layer.audit_sampled}"
            )
    if audit.no_files_found:
        print("No organizer-provided Geofabrik/OSM file was found.")
        print(f"Recommended source: {audit.recommended_source}")
    if not args.no_write:
        print(f"Audit report: {service.store.audit_report_path}")
    print(f"Files discovered: {len(sources)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
