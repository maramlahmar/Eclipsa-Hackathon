"""OSM tag selectors and module mappings for the Geofabrik pipeline.

The definitions are intentionally declarative.  They work both with raw OSM
tag columns (``amenity``, ``place``, ``landuse``, ...) and with the simplified
``fclass`` attributes used by Geofabrik's free shapefile/GeoPackage extracts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .settings import P01_NOTE, P02_NOTE, P04_NOTE, P05_NOTE


GEOMETRY_FAMILIES = frozenset({"point", "line", "polygon"})


@dataclass(frozen=True, slots=True)
class CategoryDefinition:
    """Declarative extraction rule for one logical output layer."""

    key: str
    layer_name: str
    title: str
    description: str
    target_modules: tuple[str, ...]
    geometry_families: frozenset[str] = GEOMETRY_FAMILIES
    tag_values: tuple[tuple[str, frozenset[str]], ...] = ()
    tag_present: tuple[str, ...] = ()
    tag_truthy: tuple[str, ...] = ()
    fclass_values: frozenset[str] = frozenset()
    source_layer_tokens: tuple[str, ...] = ()
    layer_implies: bool = False
    notes: tuple[str, ...] = ()

    def matches(
        self,
        tags: Mapping[str, Any],
        *,
        source_layer: str | None,
        geometry_family: str,
    ) -> bool:
        if geometry_family not in self.geometry_families:
            return False

        if self._matches_tags(tags):
            return True

        fclass = _normalise(tags.get("fclass"))
        if fclass and fclass in self.fclass_values:
            return True

        layer = (source_layer or "").lower()
        if self.source_layer_tokens and any(
            token in layer for token in self.source_layer_tokens
        ):
            if self.layer_implies:
                return True
            if fclass and fclass in self.fclass_values:
                return True

        return False

    def _matches_tags(self, tags: Mapping[str, Any]) -> bool:
        for key, values in self.tag_values:
            if _normalise(tags.get(key)) in values:
                return True
        for key in self.tag_present:
            if _has_value(tags.get(key)):
                return True
        for key in self.tag_truthy:
            if _truthy(tags.get(key)):
                return True
        return False


def _normalise(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().lower()


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and value != value:  # NaN from tabular sources
        return False
    return str(value).strip() != ""


def _truthy(value: Any) -> bool:
    text = _normalise(value)
    return text not in {"", "no", "none", "false", "0"}


PLACE_VALUES = frozenset({"city", "town", "village", "hamlet"})
HEALTHCARE_VALUES = frozenset({"hospital", "clinic", "doctors"})
EMERGENCY_AMENITY_VALUES = frozenset(
    {"fire_station", "ambulance_station", "police"}
)
EMERGENCY_VALUES = frozenset(
    {"fire_station", "ambulance_station", "fire_hydrant", "water_rescue"}
)
FOREST_LANDUSE_VALUES = frozenset(
    {"forest", "meadow", "orchard", "vineyard", "plant_nursery"}
)
FOREST_NATURAL_VALUES = frozenset(
    {"wood", "scrub", "heath", "grassland", "tree_row", "tree"}
)
WATER_NATURAL_VALUES = frozenset({"water", "wetland", "bay", "strait"})
WATER_LANDUSE_VALUES = frozenset({"reservoir", "basin", "salt_pond", "aquaculture"})
WATERWAY_VALUES = frozenset(
    {
        "river",
        "stream",
        "canal",
        "drain",
        "ditch",
        "riverbank",
        "dock",
        "dam",
        "weir",
        "waterfall",
        "rapids",
    }
)
AEROWAY_VALUES = frozenset(
    {
        "aerodrome",
        "runway",
        "taxiway",
        "apron",
        "helipad",
        "terminal",
        "hangar",
        "gate",
    }
)
PROTECTED_BOUNDARY_VALUES = frozenset({"protected_area", "national_park"})
PROTECTED_LEISURE_VALUES = frozenset({"nature_reserve"})
LANDUSE_CONTEXT_VALUES = frozenset(
    {
        "residential",
        "industrial",
        "commercial",
        "farmland",
        "retail",
        "cemetery",
        "military",
        "quarry",
        "landfill",
        "allotments",
        "recreation_ground",
        "construction",
        "brownfield",
        "greenfield",
        "village_green",
        "education",
        "religious",
    }
)

ROAD_VALUES = frozenset(
    {
        "motorway",
        "motorway_link",
        "trunk",
        "trunk_link",
        "primary",
        "primary_link",
        "secondary",
        "secondary_link",
        "tertiary",
        "tertiary_link",
        "unclassified",
        "residential",
        "service",
        "track",
        "path",
        "footway",
        "cycleway",
        "pedestrian",
        "living_street",
        "bridleway",
        "steps",
        "road",
        "construction",
        "proposed",
    }
)

CATEGORIES: tuple[CategoryDefinition, ...] = (
    CategoryDefinition(
        key="settlements",
        layer_name="settlements",
        title="Settlements",
        description="Mapped cities, towns, villages and hamlets.",
        target_modules=("P01", "P02", "P05"),
        geometry_families=frozenset({"point", "polygon"}),
        tag_values=(("place", PLACE_VALUES),),
        fclass_values=PLACE_VALUES,
        source_layer_tokens=("places",),
        notes=(P01_NOTE, P02_NOTE, P05_NOTE),
    ),
    CategoryDefinition(
        key="healthcare",
        layer_name="healthcare",
        title="Healthcare infrastructure",
        description="Mapped hospitals, clinics and doctors' facilities.",
        target_modules=("P02",),
        geometry_families=frozenset({"point", "polygon"}),
        tag_values=(
            ("amenity", HEALTHCARE_VALUES),
            ("healthcare", HEALTHCARE_VALUES),
            ("building", HEALTHCARE_VALUES),
        ),
        fclass_values=HEALTHCARE_VALUES,
        source_layer_tokens=("pois",),
        notes=(P02_NOTE,),
    ),
    CategoryDefinition(
        key="emergency_services",
        layer_name="emergency_services",
        title="Emergency services",
        description="Mapped fire stations and other relevant emergency facilities.",
        target_modules=("P02",),
        geometry_families=frozenset({"point", "polygon"}),
        tag_values=(
            ("amenity", EMERGENCY_AMENITY_VALUES),
            ("emergency", EMERGENCY_VALUES),
        ),
        fclass_values=frozenset(
            {"fire_station", "ambulance_station", "police", "fire_hydrant"}
        ),
        source_layer_tokens=("pois",),
        notes=(P02_NOTE,),
    ),
    CategoryDefinition(
        key="forests_vegetation",
        layer_name="forests_vegetation",
        title="Forests and vegetation",
        description="Mapped forests, woods and relevant vegetation classes.",
        target_modules=("P01", "P02", "P04", "P05"),
        geometry_families=frozenset({"polygon"}),
        tag_values=(
            ("landuse", FOREST_LANDUSE_VALUES),
            ("natural", FOREST_NATURAL_VALUES),
        ),
        fclass_values=frozenset(
            {
                "forest",
                "wood",
                "scrub",
                "heath",
                "grassland",
                "meadow",
                "orchard",
                "vineyard",
                "tree_row",
            }
        ),
        source_layer_tokens=("landuse", "natural"),
        notes=(P01_NOTE, P02_NOTE, P05_NOTE),
    ),
    CategoryDefinition(
        key="roads",
        layer_name="roads",
        title="Roads and access infrastructure",
        description="All mapped highway classes, retained with their original geometry.",
        target_modules=("P02", "P04", "P05"),
        geometry_families=frozenset({"line"}),
        tag_values=(("highway", ROAD_VALUES),),
        fclass_values=ROAD_VALUES,
        source_layer_tokens=("roads",),
        notes=(P02_NOTE, P04_NOTE, P05_NOTE),
    ),
    CategoryDefinition(
        key="air_transport",
        layer_name="air_transport",
        title="Air transport infrastructure",
        description="Mapped aerodromes, runways and related airfield features.",
        target_modules=("P04", "P05"),
        tag_values=(("aeroway", AEROWAY_VALUES),),
        fclass_values=AEROWAY_VALUES,
        source_layer_tokens=("transport",),
        notes=(P04_NOTE, P05_NOTE),
    ),
    CategoryDefinition(
        key="water_bodies",
        layer_name="water_bodies",
        title="Water bodies",
        description="Mapped inland water polygons and reservoirs.",
        target_modules=("P02", "P04", "P05"),
        geometry_families=frozenset({"polygon"}),
        tag_values=(
            ("natural", WATER_NATURAL_VALUES),
            ("landuse", WATER_LANDUSE_VALUES),
            ("water", frozenset({"lake", "pond", "reservoir", "river", "stream", "canal"})),
        ),
        fclass_values=frozenset({"water", "reservoir", "pond", "lake", "wetland"}),
        source_layer_tokens=("water",),
        notes=(P02_NOTE, P04_NOTE, P05_NOTE),
    ),
    CategoryDefinition(
        key="waterways",
        layer_name="waterways",
        title="Waterways",
        description="Mapped rivers, streams, canals and other waterway lines.",
        target_modules=("P05",),
        geometry_families=frozenset({"line"}),
        tag_values=(("waterway", WATERWAY_VALUES),),
        fclass_values=WATERWAY_VALUES,
        source_layer_tokens=("waterways",),
        notes=(P05_NOTE,),
    ),
    CategoryDefinition(
        key="protected_areas",
        layer_name="protected_areas",
        title="Protected areas",
        description="Mapped protected areas, national parks and nature reserves.",
        target_modules=("P02", "P04", "P05"),
        geometry_families=frozenset({"polygon"}),
        tag_values=(
            ("boundary", PROTECTED_BOUNDARY_VALUES),
            ("leisure", PROTECTED_LEISURE_VALUES),
        ),
        tag_present=("protect_class", "protection_title"),
        fclass_values=frozenset(
            {"protected_area", "national_park", "nature_reserve"}
        ),
        source_layer_tokens=("protected",),
        layer_implies=True,
        notes=(P02_NOTE, P04_NOTE, P05_NOTE),
    ),
    CategoryDefinition(
        key="buildings",
        layer_name="buildings",
        title="Buildings",
        description="All mapped building footprints, retained as original polygons.",
        target_modules=("P02", "P04", "P05"),
        geometry_families=frozenset({"polygon"}),
        tag_truthy=("building",),
        fclass_values=frozenset({"building", "yes"}),
        source_layer_tokens=("buildings",),
        layer_implies=True,
        notes=(P02_NOTE, P04_NOTE),
    ),
    CategoryDefinition(
        key="landuse_context",
        layer_name="landuse_context",
        title="Land-use context",
        description=(
            "Mapped non-forest land-use classes useful as incident context. "
            "This is not a fire-risk classification."
        ),
        target_modules=("P01", "P02", "P05"),
        geometry_families=frozenset({"polygon"}),
        tag_values=(("landuse", LANDUSE_CONTEXT_VALUES),),
        fclass_values=LANDUSE_CONTEXT_VALUES,
        source_layer_tokens=("landuse",),
        notes=(P01_NOTE, P02_NOTE, P05_NOTE),
    ),
)

CATEGORY_BY_KEY = {category.key: category for category in CATEGORIES}
CATEGORY_BY_LAYER = {category.layer_name: category for category in CATEGORIES}
CATEGORY_KEYS = tuple(category.key for category in CATEGORIES)

MODULE_LAYERS: dict[str, dict[str, object]] = {
    "P01_FIREFINGERPRINT": {
        "purpose": "Fire context: nearby forests, settlements and land use.",
        "layers": ["forests_vegetation", "settlements", "landuse_context"],
        "note": P01_NOTE,
    },
    "P02_FIREFUTURE": {
        "purpose": (
            "Exposure context: settlements, healthcare, emergency services, "
            "roads, forests, protected areas, water and buildings."
        ),
        "layers": [
            "settlements",
            "healthcare",
            "emergency_services",
            "roads",
            "forests_vegetation",
            "protected_areas",
            "water_bodies",
            "buildings",
        ],
        "note": P02_NOTE,
    },
    "P04_DRONE_GUARDIAN": {
        "purpose": (
            "Geographical context for drone operations: roads, mapped "
            "airfields, buildings, water and protected areas."
        ),
        "layers": [
            "roads",
            "air_transport",
            "buildings",
            "water_bodies",
            "protected_areas",
            "forests_vegetation",
        ],
        "note": P04_NOTE,
    },
    "P05_SMARTSWEEP": {
        "purpose": "Geographical context for reconnaissance planning.",
        "layers": [
            "settlements",
            "roads",
            "water_bodies",
            "waterways",
            "forests_vegetation",
            "protected_areas",
            "air_transport",
        ],
        "note": P05_NOTE,
    },
}


def normalise_geometry_family(geometry_type: str | None) -> str | None:
    """Map a Shapely/GeoJSON geometry type to ``point``/``line``/``polygon``."""

    if not geometry_type:
        return None
    text = geometry_type.strip().lower()
    if text in {"point", "multipoint"}:
        return "point"
    if text in {"linestring", "multilinestring"}:
        return "line"
    if text in {"polygon", "multipolygon"}:
        return "polygon"
    return None


def classify_tags(
    tags: Mapping[str, Any],
    *,
    source_layer: str | None,
    geometry_family: str,
) -> list[str]:
    """Return all logical layer keys matched by one feature."""

    matched: list[str] = []
    for category in CATEGORIES:
        if category.matches(
            tags,
            source_layer=source_layer,
            geometry_family=geometry_family,
        ):
            matched.append(category.key)
    return matched


def categories_for_module(module: str) -> list[CategoryDefinition]:
    """Return category definitions requested by a module."""

    entry = MODULE_LAYERS.get(module)
    if not entry:
        return []
    layer_names = set(entry["layers"])
    return [
        category
        for category in CATEGORIES
        if category.layer_name in layer_names
    ]


__all__ = [
    "CATEGORIES",
    "CATEGORY_BY_KEY",
    "CATEGORY_BY_LAYER",
    "CATEGORY_KEYS",
    "CategoryDefinition",
    "MODULE_LAYERS",
    "categories_for_module",
    "classify_tags",
    "normalise_geometry_family",
]
