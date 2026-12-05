import { priorityFromCategory } from "../../components/map/incidentZones";
import type {
  Coordinate,
  P1IncidentObservation,
  Priority,
} from "../../types";
import {
  AUTHORITY_BOUNDARY_ATTRIBUTION,
  GEOFENCE_CONTEXT_NOTE,
} from "./authorityData";
import type {
  AuthorityAssignment,
  AuthorityIncident,
  ContextFeature,
  GeographicContext,
  IncidentFilters,
  IncidentReport,
  IncidentStatus,
  NotificationPreview,
  NotificationPreviewField,
  NotificationPreviewSection,
  PropagationEstimate,
} from "./authorityTypes";
import { distanceToGeometryKm } from "./jurisdiction";

const GENERIC_REGION = /^incident\b/i;

function finite(value: unknown): number | null {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function text(value: unknown): string | null {
  const raw = String(value ?? "").trim();
  return raw ? raw : null;
}

export function dateKey(value: string | null | undefined): string {
  return String(value || "").slice(0, 10);
}

/** Keeps coordinates and UTC timestamps readable inside RTL layouts. */
export function ltrIsolate(value: string): string {
  return `\u2066${value}\u2069`;
}

export function formatUtc(value: string | null | undefined): string {
  const raw = String(value || "");
  if (!raw) return "—";
  return ltrIsolate(
    `${raw.replace("T", " ").replace("Z", "").slice(0, 16)} UTC`,
  );
}

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value == null || !Number.isFinite(value)) return "—";
  return value.toFixed(digits);
}

export function formatCoordinate(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value)
    ? "—"
    : ltrIsolate(value.toFixed(5));
}

export function coordinateText(incident: AuthorityIncident): string {
  if (incident.latitude == null || incident.longitude == null) return "";
  return ltrIsolate(
    `${incident.latitude.toFixed(5)}, ${incident.longitude.toFixed(5)}`,
  );
}

export function mapIncidentStatus(rawStatus: unknown): IncidentStatus {
  const value = String(rawStatus || "").toLowerCase();
  if (value.includes("false")) return "False Positive";
  if (value.includes("resolved")) return "Resolved";
  if (value.includes("confirm")) return "Confirmed";
  if (value.includes("verif")) return "Under Verification";
  return "Detected";
}

function normalizeConfidence(value: unknown): string | null {
  const raw = String(value || "").trim();
  if (!raw) return null;
  const lower = raw.toLowerCase();
  if (lower.includes("high")) return "High";
  if (lower.includes("nominal") || lower.includes("medium")) return "Nominal";
  if (lower.includes("low")) return "Low";
  return raw;
}

function summarizeConfidence(observations: P1IncidentObservation[]): string | null {
  const counts = new Map<string, number>();
  for (const observation of observations) {
    const label = normalizeConfidence(
      observation.confidence_class || observation.confidence_raw,
    );
    if (!label) continue;
    counts.set(label, (counts.get(label) || 0) + 1);
  }
  if (!counts.size) return null;
  return [...counts.entries()]
    .sort((left, right) => right[1] - left[1])
    .map(([label, count]) => `${label} (${count})`)
    .join(" · ");
}

function summarizeSatellite(
  incident: AuthorityIncident,
  observations: P1IncidentObservation[],
): string | null {
  const satellites = [
    ...new Set(
      observations
        .map((observation) => text(observation.satellite))
        .filter((value): value is string => Boolean(value)),
    ),
  ];
  if (satellites.length) {
    return satellites.length > 2
      ? `${satellites.slice(0, 2).join(", ")} +${satellites.length - 2}`
      : satellites.join(", ");
  }
  return incident.satellite;
}

function median(values: number[]): number | null {
  if (!values.length) return null;
  const sorted = [...values].sort((left, right) => left - right);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function normalizeIncident(
  raw: any,
  validationStatus?: IncidentStatus,
): AuthorityIncident {
  const latitude = finite(raw?.latitude ?? raw?.centroid_latitude);
  const longitude = finite(raw?.longitude ?? raw?.centroid_longitude);
  const coordinate: Coordinate | null =
    latitude != null && longitude != null ? [latitude, longitude] : null;
  const priorityCategory = String(
    raw?.priority?.priority_category || raw?.priority_category || "LOW_PRIORITY",
  ).toUpperCase();
  const priority: Priority = priorityFromCategory(priorityCategory);
  const id = String(raw?.incident_id || raw?.id || "UNKNOWN");
  const rawWilaya = text(raw?.wilaya || raw?.admin_area);
  const rawCommune = text(raw?.commune || raw?.municipality);
  const region = text(raw?.region);
  const name =
    text(raw?.name) ||
    text(raw?.incident_name) ||
    `Incident ${id.replace(/^P01-TEMP-/, "")}`;

  return {
    id,
    name,
    status: validationStatus || mapIncidentStatus(raw?.status),
    detectedAt: text(raw?.start_time_utc || raw?.detected_at || raw?.acquisition_utc),
    lastObservationAt: text(raw?.end_time_utc || raw?.last_observation_utc),
    latitude,
    longitude,
    coordinate,
    satellite: text(raw?.satellite || raw?.source),
    confidence: text(raw?.confidence_summary || raw?.confidence_class),
    frpMw: finite(raw?.positive_frp_median_mw ?? raw?.metrics?.positive_frp_median_mw ?? raw?.frp_mean_mw),
    estimatedAreaKm2: finite(raw?.estimated_area_km2 ?? raw?.metrics?.area_km2),
    hotspotCount: Math.max(
      0,
      Number(raw?.observation_count ?? raw?.metrics?.observation_count ?? 0) || 0,
    ),
    clusterNodeCount: Math.max(0, Number(raw?.cluster_node_count ?? 0) || 0),
    priority,
    priorityCategory,
    bbox: raw?.bbox && typeof raw.bbox === "object" ? raw.bbox : null,
    source: text(raw?.source) || "FIRMS",
    sourceDataset: text(raw?.source_dataset) || "P01 FireFingerprint",
    wilaya: rawWilaya && !GENERIC_REGION.test(rawWilaya) ? rawWilaya : null,
    commune: rawCommune && !GENERIC_REGION.test(rawCommune) ? rawCommune : null,
    jurisdiction: null,
    raw,
  };
}

/** Enriches an incident with the observation-derived fields used by the report. */
export function enrichIncidentFromObservations(
  incident: AuthorityIncident,
  observations: P1IncidentObservation[],
): AuthorityIncident {
  const positiveFrp = observations
    .map((observation) => finite(observation.frp_mw))
    .filter((value): value is number => value != null && value > 0);
  const observationLast = observations
    .map((observation) => text(observation.acq_datetime_utc))
    .filter((value): value is string => Boolean(value))
    .sort()
    .at(-1);
  return {
    ...incident,
    satellite: summarizeSatellite(incident, observations) || incident.satellite,
    confidence: summarizeConfidence(observations) || incident.confidence,
    frpMw: incident.frpMw ?? median(positiveFrp),
    hotspotCount: Math.max(incident.hotspotCount, observations.length),
    lastObservationAt: observationLast || incident.lastObservationAt,
  };
}

export function haversineKm(from: Coordinate, to: Coordinate): number {
  const radius = 6371;
  const toRad = (value: number) => (value * Math.PI) / 180;
  const dLat = toRad(to[0] - from[0]);
  const dLon = toRad(to[1] - from[1]);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(from[0])) *
      Math.cos(toRad(to[0])) *
      Math.sin(dLon / 2) ** 2;
  return 2 * radius * Math.asin(Math.sqrt(a));
}

function bearingDegrees(from: Coordinate, to: Coordinate): number {
  const toRad = (value: number) => (value * Math.PI) / 180;
  const toDeg = (value: number) => (value * 180) / Math.PI;
  const y = Math.sin(toRad(to[1] - from[1])) * Math.cos(toRad(to[0]));
  const x =
    Math.cos(toRad(from[0])) * Math.sin(toRad(to[0])) -
    Math.sin(toRad(from[0])) *
      Math.cos(toRad(to[0])) *
      Math.cos(toRad(to[1] - from[1]));
  return (toDeg(Math.atan2(y, x)) + 360) % 360;
}

function compassDirection(bearing: number | null): string | null {
  if (bearing == null) return null;
  const labels = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  return labels[Math.round(bearing / 45) % 8];
}

function centroid(points: Coordinate[]): Coordinate {
  return [
    points.reduce((sum, point) => sum + point[0], 0) / points.length,
    points.reduce((sum, point) => sum + point[1], 0) / points.length,
  ];
}

/**
 * Estimates displacement from the earliest and latest observation thirds.
 * A single observation or a sub-hour window is deliberately reported as
 * insufficient rather than converted into a fake speed.
 */
export function estimatePropagation(
  observations: P1IncidentObservation[],
): PropagationEstimate {
  const valid = observations
    .filter(
      (observation) =>
        finite(observation.latitude) != null &&
        finite(observation.longitude) != null &&
        Boolean(observation.acq_datetime_utc),
    )
    .map((observation) => ({
      coordinate: [
        Number(observation.latitude),
        Number(observation.longitude),
      ] as Coordinate,
      time: Date.parse(observation.acq_datetime_utc),
    }))
    .filter((item) => Number.isFinite(item.time))
    .sort((left, right) => left.time - right.time);

  const uniqueTimes = new Set(valid.map((item) => item.time));
  if (valid.length < 4 || uniqueTimes.size < 2) {
    return {
      status: "insufficient",
      speedKmh: null,
      bearingDeg: null,
      direction: null,
      sampleCount: valid.length,
      windowHours: null,
      methodNoteKey: "authorityV2.propagationInsufficient",
    };
  }

  const firstTime = valid[0].time;
  const lastTime = valid[valid.length - 1].time;
  const windowHours = (lastTime - firstTime) / 3_600_000;
  if (windowHours < 1) {
    return {
      status: "insufficient",
      speedKmh: null,
      bearingDeg: null,
      direction: null,
      sampleCount: valid.length,
      windowHours,
      methodNoteKey: "authorityV2.propagationInsufficient",
    };
  }

  const firstSlice = valid.slice(0, Math.max(1, Math.floor(valid.length / 3)));
  const lastSlice = valid.slice(Math.max(1, Math.ceil((2 * valid.length) / 3)));
  const start = centroid(firstSlice.map((item) => item.coordinate));
  const end = centroid(lastSlice.map((item) => item.coordinate));
  const distanceKm = haversineKm(start, end);
  const speedKmh = distanceKm / windowHours;
  const bearing = distanceKm > 0.05 ? bearingDegrees(start, end) : null;

  return {
    status: "available",
    speedKmh,
    bearingDeg: bearing,
    direction:
      distanceKm > 0.05 ? compassDirection(bearing) : "Stationary",
    sampleCount: valid.length,
    windowHours,
    methodNoteKey: "authorityV2.propagationMethod",
  };
}

function classifyContext(category: string, name: string): {
  forests: boolean;
  settlements: boolean;
  critical: boolean;
  roads: boolean;
} {
  const haystack = `${category} ${name}`.toLowerCase();
  return {
    forests: /forest|vegetation|wood|maquis|for[eê]t/.test(haystack),
    settlements: /hospital_town|settlement|town|city|village|commune|municipality/.test(haystack),
    critical: /hospital|clinic|emergency|airport|aerodrome|power|water|telecom|town/.test(haystack),
    roads: /road|highway|route|motorway/.test(haystack),
  };
}

function contextFeature(feature: any, distanceKm: number): ContextFeature {
  const properties = feature?.properties || {};
  return {
    id: String(properties.zone_id || properties.id || properties.name || "context"),
    name: String(properties.name || properties.zone_id || "Mapped zone"),
    category: String(properties.category || properties.landuse || "mapped zone"),
    distanceKm,
    source: "OpenStreetMap / Geofabrik geofence",
  };
}

export function buildGeographicContext(
  incident: AuthorityIncident,
  geofences: any,
  maxKm = 25,
): GeographicContext {
  const nearbyForests: ContextFeature[] = [];
  const nearbySettlements: ContextFeature[] = [];
  const nearbyRoads: ContextFeature[] = [];
  const criticalInfrastructure: ContextFeature[] = [];
  const threatenedAreas: ContextFeature[] = [];

  if (incident.coordinate && Array.isArray(geofences?.features)) {
    for (const feature of geofences.features) {
      const distanceKm = distanceToGeometryKm(
        incident.coordinate,
        feature?.geometry,
      );
      if (distanceKm == null || distanceKm > maxKm) continue;
      const context = contextFeature(feature, distanceKm);
      const classification = classifyContext(context.category, context.name);
      if (classification.forests) nearbyForests.push(context);
      if (classification.settlements) nearbySettlements.push(context);
      if (classification.critical) criticalInfrastructure.push(context);
      if (classification.roads) nearbyRoads.push(context);
      if (distanceKm <= 10) threatenedAreas.push(context);
    }
  }

  const sort = (items: ContextFeature[]) =>
    items.sort((left, right) => left.distanceKm - right.distanceKm).slice(0, 4);

  return {
    nearbyForests: sort(nearbyForests),
    nearbySettlements: sort(nearbySettlements),
    nearbyRoads: sort(nearbyRoads),
    criticalInfrastructure: sort(criticalInfrastructure),
    threatenedAreas: sort(threatenedAreas),
    populationAtRisk: null,
    affectedAreaHa:
      incident.estimatedAreaKm2 != null
        ? incident.estimatedAreaKm2 * 100
        : null,
    noteKeys: [
      "authorityV2.geofenceContextIncomplete",
      "authorityV2.threatenedProximityNote",
      "authorityV2.populationUnavailable",
      "authorityV2.roadsUnavailable",
    ],
  };
}

function latestTimestamp(values: Array<string | null | undefined>): string | null {
  return (
    values
      .map((value) => String(value || ""))
      .filter(Boolean)
      .sort()
      .at(-1) || null
  );
}

export function buildReport(
  incident: AuthorityIncident,
  observations: P1IncidentObservation[],
  reportId: string,
  generatedAt: string,
  geographic: GeographicContext,
): IncidentReport {
  const propagation = estimatePropagation(observations);
  return {
    reportId,
    incidentId: incident.id,
    generatedAt,
    lastDataUpdate: latestTimestamp([
      incident.lastObservationAt,
      ...observations.map((observation) => observation.acq_datetime_utc),
    ]),
    dataSources: [
      "P01 FireFingerprint — FIRMS thermal detections",
      "P01 DBSCAN cluster nodes and incident observations",
      "P01 cluster bounding-box extent (not a verified perimeter)",
      GEOFENCE_CONTEXT_NOTE,
      `${AUTHORITY_BOUNDARY_ATTRIBUTION} (wilaya boundaries, when available)`,
    ],
    fire: {
      estimatedAreaHa:
        incident.estimatedAreaKm2 != null
          ? incident.estimatedAreaKm2 * 100
          : null,
      frpMw: incident.frpMw,
      confidence: incident.confidence,
      hotspotCount: incident.hotspotCount,
      propagation,
      lastObservationAt: incident.lastObservationAt,
    },
    geographic,
    intervention: {
      treatedAreaHa: null,
      underInterventionAreaHa: null,
      awaitingInterventionAreaHa: null,
      status: null,
      lastUpdate: null,
      noteKey: "authorityV2.noInterventionUpdate",
    },
  };
}

function valueOr(
  value: string | null | undefined,
  fallbackKey: string,
  t: (key: string) => string,
): string {
  return value && value.trim() ? value : t(fallbackKey);
}

function contextList(
  items: ContextFeature[],
  t: (key: string) => string,
  emptyKey = "authorityV2.notAvailable",
): string {
  if (!items.length) return t(emptyKey);
  return items
    .map(
      (item) =>
        `${item.name} (${item.category}, ${item.distanceKm.toFixed(1)} km)`,
    )
    .join(" · ");
}

export function buildNotificationPreview(
  report: IncidentReport,
  assignment: AuthorityAssignment,
  incident: AuthorityIncident,
  t: (key: string) => string,
): NotificationPreview {
  const gps = coordinateText(incident) || t("authorityV2.notAvailable");
  const area =
    report.fire.estimatedAreaHa != null
      ? `${formatNumber(report.fire.estimatedAreaHa, 1)} ha`
      : t("authorityV2.notAvailable");
  const frp =
    report.fire.frpMw != null
      ? `${formatNumber(report.fire.frpMw, 1)} MW`
      : t("authorityV2.notAvailable");
  const directionValue =
    report.fire.propagation.direction === "Stationary"
      ? t("authorityV2.stationary")
      : report.fire.propagation.direction || t("authorityV2.notAvailable");
  const bearingValue =
    report.fire.propagation.bearingDeg != null
      ? ` (${formatNumber(report.fire.propagation.bearingDeg, 0)}°)`
      : "";
  const propagation =
    report.fire.propagation.status === "available"
      ? `${formatNumber(report.fire.propagation.speedKmh, 2)} km/h · ${directionValue}${bearingValue}`
      : t("authorityV2.insufficientTemporal");
  const baseFields: NotificationPreviewField[] = [
    { labelKey: "authorityV2.incidentId", value: incident.id },
    { labelKey: "authorityV2.gpsCoordinates", value: gps },
    {
      labelKey: "authorityV2.wilayaCommune",
      value: valueOr(
        [incident.wilaya, incident.commune].filter(Boolean).join(" / "),
        "authorityV2.notAvailable",
        t,
      ),
    },
    { labelKey: "authorityV2.validationStatus", value: t(`status.${incident.status}`) },
    { labelKey: "authorityV2.estimatedFireArea", value: area },
    { labelKey: "authorityV2.frp", value: frp },
    { labelKey: "authorityV2.propagationSpeedDirection", value: propagation },
    { labelKey: "authorityV2.lastObservation", value: formatUtc(report.fire.lastObservationAt) },
  ];

  const sections: NotificationPreviewSection[] = [];
  if (assignment.definition.id === "CP") {
    sections.push({
      titleKey: "authorityV2.cp.previewTitle",
      fields: [
        ...baseFields,
        {
          labelKey: "authorityV2.potentiallyThreatenedSettlements",
          value: contextList(
            report.geographic.nearbySettlements,
            t,
            "authorityV2.noMappedSettlement",
          ),
        },
        {
          labelKey: "authorityV2.nearbyRoadsAccess",
          value: contextList(
            report.geographic.nearbyRoads,
            t,
            "authorityV2.roadsUnavailable",
          ),
        },
        {
          labelKey: "authorityV2.interventionProgress",
          value: t("authorityV2.noInterventionUpdate"),
        },
      ],
    });
  } else if (assignment.definition.id === "FS") {
    sections.push({
      titleKey: "authorityV2.fs.previewTitle",
      fields: [
        ...baseFields,
        {
          labelKey: "authorityV2.forestLocation",
          value: contextList(
            report.geographic.nearbyForests,
            t,
            "authorityV2.noMappedForest",
          ),
        },
        {
          labelKey: "authorityV2.estimatedAffectedForestArea",
          value: t("authorityV2.forestAreaUnavailable"),
        },
        {
          labelKey: "authorityV2.vegetationInformation",
          value: t("authorityV2.vegetationUnavailable"),
        },
        {
          labelKey: "authorityV2.areasUnderIntervention",
          value: t("authorityV2.noInterventionUpdate"),
        },
      ],
    });
  } else {
    sections.push({
      titleKey: "authorityV2.la.previewTitle",
      fields: [
        ...baseFields,
        {
          labelKey: "authorityV2.nearbySettlements",
          value: contextList(
            report.geographic.nearbySettlements,
            t,
            "authorityV2.noMappedSettlement",
          ),
        },
        {
          labelKey: "authorityV2.potentiallyThreatenedPopulation",
          value: t("authorityV2.populationUnavailable"),
        },
        {
          labelKey: "authorityV2.criticalInfrastructure",
          value: contextList(
            report.geographic.criticalInfrastructure,
            t,
            "authorityV2.noMappedInfrastructure",
          ),
        },
        {
          labelKey: "authorityV2.publicWarningRequirements",
          value: t("authorityV2.publicWarningCoordination"),
        },
      ],
    });
  }

  return {
    authorityId: assignment.definition.id,
    authorityNameKey: assignment.definition.nameKey,
    introKey: `authorityV2.${assignment.definition.id.toLowerCase()}.intro`,
    sections,
    warningKeys: [
      "authorityV2.prototypeNoLiveAccount",
      "authorityV2.noEvacuationOrBroadcastClaim",
      "authorityV2.confirmedOnly",
    ],
  };
}

export function filterIncidents(
  incidents: AuthorityIncident[],
  query: string,
  filters: IncidentFilters,
): AuthorityIncident[] {
  const needle = query.trim().toLowerCase();
  return incidents.filter((incident) => {
    if (filters.status !== "all" && incident.status !== filters.status) {
      return false;
    }
    if (filters.wilaya !== "all" && incident.wilaya !== filters.wilaya) {
      return false;
    }
    if (filters.severity !== "all" && incident.priority !== filters.severity) {
      return false;
    }
    if (filters.date && dateKey(incident.detectedAt) !== filters.date) {
      return false;
    }
    if (!needle) return true;
    const haystack = [
      incident.name,
      incident.id,
      incident.wilaya,
      incident.commune,
      incident.latitude != null ? incident.latitude.toFixed(5) : null,
      incident.longitude != null ? incident.longitude.toFixed(5) : null,
      coordinateText(incident),
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return haystack.includes(needle);
  });
}

export function getWilayaOptions(incidents: AuthorityIncident[]): string[] {
  return [...new Set(incidents.map((incident) => incident.wilaya).filter(Boolean))]
    .map(String)
    .sort((left, right) => left.localeCompare(right));
}

export function reportIdFor(incidentId: string, generatedAt: string): string {
  const stamp = generatedAt.replace(/[-:TZ.]/g, "").slice(0, 14);
  const safeId = incidentId.replace(/[^A-Za-z0-9]/g, "-");
  return `RPT-${safeId}-${stamp}`;
}
