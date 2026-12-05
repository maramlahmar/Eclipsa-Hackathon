import type { Coordinate } from "../../types";
import { AUTHORITY_BOUNDARY_ASSET, AUTHORITY_DEFINITIONS } from "./authorityData";
import type {
  AuthorityAssignment,
  AuthorityIncident,
  JurisdictionResolution,
} from "./authorityTypes";

type Ring = number[][];
type BoundaryFeature = {
  type: "Feature";
  properties?: Record<string, any>;
  geometry?: {
    type?: string;
    coordinates?: any;
  };
};

let boundaryCache: BoundaryFeature[] | null = null;
let boundaryPromise: Promise<BoundaryFeature[]> | null = null;

/** Loads the real DZA ADM1 wilaya boundaries shipped in public/assets. */
export async function loadWilayaBoundaries(): Promise<BoundaryFeature[]> {
  if (boundaryCache) return boundaryCache;
  if (boundaryPromise) return boundaryPromise;
  boundaryPromise = fetch(AUTHORITY_BOUNDARY_ASSET)
    .then((response) => {
      if (!response.ok) throw new Error(`Boundary dataset HTTP ${response.status}`);
      return response.json();
    })
    .then((payload: any) => {
      const features = Array.isArray(payload?.features)
        ? payload.features
        : payload?.type === "Feature"
          ? [payload]
          : [];
      boundaryCache = features.filter(
        (feature: any) =>
          feature?.geometry?.type === "Polygon" ||
          feature?.geometry?.type === "MultiPolygon",
      );
      return boundaryCache ?? [];
    })
    .catch((error) => {
      boundaryPromise = null;
      throw error;
    });
  return boundaryPromise;
}

function pointInRing(lon: number, lat: number, ring: Ring): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = Number(ring[i]?.[0]);
    const yi = Number(ring[i]?.[1]);
    const xj = Number(ring[j]?.[0]);
    const yj = Number(ring[j]?.[1]);
    if (![xi, yi, xj, yj].every(Number.isFinite)) continue;
    const intersects =
      yi > lat !== yj > lat &&
      lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi;
    if (intersects) inside = !inside;
  }
  return inside;
}

function pointInPolygon(lon: number, lat: number, rings: Ring[]): boolean {
  if (!rings.length || !pointInRing(lon, lat, rings[0])) return false;
  return !rings.slice(1).some((hole) => pointInRing(lon, lat, hole));
}

function pointInGeometry(lon: number, lat: number, geometry: any): boolean {
  if (!geometry) return false;
  if (geometry.type === "Polygon") {
    return pointInPolygon(lon, lat, geometry.coordinates as Ring[]);
  }
  if (geometry.type === "MultiPolygon") {
    return (geometry.coordinates as Ring[][]).some((polygon) =>
      pointInPolygon(lon, lat, polygon),
    );
  }
  return false;
}

function bboxArea(feature: BoundaryFeature): number {
  const coords: number[][] = [];
  const walk = (value: any) => {
    if (!Array.isArray(value)) return;
    if (
      value.length >= 2 &&
      typeof value[0] === "number" &&
      typeof value[1] === "number"
    ) {
      coords.push([value[0], value[1]]);
      return;
    }
    value.forEach(walk);
  };
  walk(feature.geometry?.coordinates);
  if (!coords.length) return Number.MAX_SAFE_INTEGER;
  const lons = coords.map((item) => item[0]);
  const lats = coords.map((item) => item[1]);
  return (
    (Math.max(...lons) - Math.min(...lons)) *
    (Math.max(...lats) - Math.min(...lats))
  );
}

function projectToKm(point: Coordinate, origin: Coordinate): { x: number; y: number } {
  const lat0 = (origin[0] * Math.PI) / 180;
  return {
    x: (point[1] - origin[1]) * 111.32 * Math.cos(lat0),
    y: (point[0] - origin[0]) * 110.57,
  };
}

function pointToSegmentKm(point: Coordinate, a: Coordinate, b: Coordinate): number {
  const p = projectToKm(point, point);
  const pa = projectToKm(a, point);
  const pb = projectToKm(b, point);
  const dx = pb.x - pa.x;
  const dy = pb.y - pa.y;
  const lengthSquared = dx * dx + dy * dy;
  if (lengthSquared === 0) return Math.hypot(p.x - pa.x, p.y - pa.y);
  let t = ((p.x - pa.x) * dx + (p.y - pa.y) * dy) / lengthSquared;
  t = Math.max(0, Math.min(1, t));
  const nearestX = pa.x + t * dx;
  const nearestY = pa.y + t * dy;
  return Math.hypot(p.x - nearestX, p.y - nearestY);
}

function distanceToRingKm(point: Coordinate, ring: Ring): number {
  let min = Number.POSITIVE_INFINITY;
  for (let index = 0; index < ring.length - 1; index += 1) {
    const a = ring[index];
    const b = ring[index + 1];
    if (!a || !b) continue;
    const from: Coordinate = [Number(a[1]), Number(a[0])];
    const to: Coordinate = [Number(b[1]), Number(b[0])];
    if (![...from, ...to].every(Number.isFinite)) continue;
    min = Math.min(min, pointToSegmentKm(point, from, to));
  }
  return min;
}

/** Approximate distance in km from a point to a GeoJSON geometry. */
export function distanceToGeometryKm(
  point: Coordinate,
  geometry: any,
): number | null {
  if (!geometry) return null;
  const lon = point[1];
  const lat = point[0];
  if (pointInGeometry(lon, lat, geometry)) return 0;

  if (geometry.type === "Polygon") {
    const rings = geometry.coordinates as Ring[];
    if (!rings.length) return null;
    return distanceToRingKm(point, rings[0]);
  }
  if (geometry.type === "MultiPolygon") {
    const polygons = geometry.coordinates as Ring[][];
    const distances = polygons
      .map((polygon) => (polygon[0] ? distanceToRingKm(point, polygon[0]) : null))
      .filter((value): value is number => value != null && Number.isFinite(value));
    return distances.length ? Math.min(...distances) : null;
  }
  if (geometry.type === "LineString") {
    const ring = geometry.coordinates as Ring;
    const distance = distanceToRingKm(point, ring);
    return Number.isFinite(distance) ? distance : null;
  }
  if (geometry.type === "Point") {
    const coordinates = geometry.coordinates as number[];
    const target: Coordinate = [Number(coordinates[1]), Number(coordinates[0])];
    if (![...target].every(Number.isFinite)) return null;
    const projected = projectToKm(target, point);
    return Math.hypot(projected.x, projected.y);
  }
  return null;
}

function explicitWilaya(incident: AuthorityIncident): string | null {
  const value = String(incident.wilaya || "").trim();
  if (!value || /^incident\b/i.test(value)) return null;
  return value;
}

function explicitCommune(incident: AuthorityIncident): string | null {
  const value = String(incident.commune || "").trim();
  if (!value || /^incident\b/i.test(value)) return null;
  return value;
}

/**
 * Resolves the responsible wilaya from the incident fields first, then from the
 * loaded ADM1 boundary dataset. No nearest-office or nearest-city heuristic is
 * used. If no jurisdiction can be established, the result stays unavailable.
 */
export function resolveJurisdiction(
  incident: AuthorityIncident,
  boundaries: BoundaryFeature[],
  geofences: any,
): JurisdictionResolution {
  const wilayaFromIncident = explicitWilaya(incident);
  if (wilayaFromIncident) {
    return {
      status: "resolved",
      wilaya: wilayaFromIncident,
      commune: explicitCommune(incident),
      source: "incident",
      boundaryName: null,
      noteKey: "authorityV2.jurisdictionFromIncident",
    };
  }

  if (incident.coordinate && boundaries.length) {
    const [lat, lon] = incident.coordinate;
    const matches = boundaries
      .filter((feature) => pointInGeometry(lon, lat, feature.geometry))
      .sort((left, right) => bboxArea(left) - bboxArea(right));
    if (matches[0]) {
      const name = String(matches[0].properties?.shapeName || "").trim();
      if (name) {
        return {
          status: "resolved",
          wilaya: name,
          commune: explicitCommune(incident),
          source: "boundary",
          boundaryName: name,
          noteKey: "authorityV2.jurisdictionFromBoundary",
        };
      }
    }
  }

  if (incident.coordinate && geofences?.features?.length) {
    const [lat, lon] = incident.coordinate;
    for (const feature of geofences.features) {
      if (!pointInGeometry(lon, lat, feature?.geometry)) continue;
      const properties = feature?.properties || {};
      const wilaya = String(
        properties.wilaya || properties.admin_area || properties.province || "",
      ).trim();
      const commune = String(
        properties.commune || properties.municipality || properties.city || "",
      ).trim();
      if (wilaya || commune) {
        return {
          status: wilaya ? "resolved" : "partial",
          wilaya: wilaya || null,
          commune: commune || null,
          source: "boundary",
          boundaryName: String(properties.name || properties.zone_id || ""),
          noteKey: "authorityV2.jurisdictionFromGeofence",
        };
      }
    }
  }

  return {
    status: "unavailable",
    wilaya: null,
    commune: null,
    source: "none",
    boundaryName: null,
    noteKey: "authorityV2.jurisdictionUnavailableNote",
  };
}

export function assignAuthorities(
  jurisdiction: JurisdictionResolution,
): AuthorityAssignment[] {
  const label = [jurisdiction.wilaya, jurisdiction.commune]
    .filter(Boolean)
    .join(" / ");
  const available = Boolean(jurisdiction.wilaya);
  return AUTHORITY_DEFINITIONS.map((definition) => ({
    definition,
    available,
    jurisdictionLabel: label || null,
    assignmentNoteKey: available
      ? "authorityV2.assignedByJurisdiction"
      : "authorityV2.assignmentUnavailable",
  }));
}
