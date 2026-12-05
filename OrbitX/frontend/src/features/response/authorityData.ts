import type { AuthorityDefinition } from "./authorityTypes";

/**
 * The three authority categories are fixed by the coordination workflow.
 * No nearest-office lookup is performed: assignment is derived from the
 * incident jurisdiction only.
 */
export const AUTHORITY_DEFINITIONS: AuthorityDefinition[] = [
  {
    id: "CP",
    category: "Civil Protection",
    nameKey: "authorityV2.cp.name",
    shortNameKey: "authorityV2.cp.shortName",
    responsibilityKey: "authorityV2.cp.responsibility",
    buttonKey: "authorityV2.cp.button",
    accent: "#ef5b5a",
    icon: "shield",
  },
  {
    id: "FS",
    category: "Forest Services",
    nameKey: "authorityV2.fs.name",
    shortNameKey: "authorityV2.fs.shortName",
    responsibilityKey: "authorityV2.fs.responsibility",
    buttonKey: "authorityV2.fs.button",
    accent: "#2f9e6f",
    icon: "trees",
  },
  {
    id: "LA",
    category: "Local Authorities",
    nameKey: "authorityV2.la.name",
    shortNameKey: "authorityV2.la.shortName",
    responsibilityKey: "authorityV2.la.responsibility",
    buttonKey: "authorityV2.la.button",
    accent: "#20a8c7",
    icon: "building",
  },
];

export const AUTHORITY_BOUNDARY_ASSET =
  "/assets/geoBoundaries-DZA-ADM1_simplified.geojson";

export const AUTHORITY_BOUNDARY_ATTRIBUTION =
  "geoBoundaries DZA ADM1 (2017), ODbL 1.0 / OpenStreetMap contributors";

export const GEOFENCE_CONTEXT_NOTE =
  "Organizer-provided geofences only; not a complete forest, settlement or road inventory.";
