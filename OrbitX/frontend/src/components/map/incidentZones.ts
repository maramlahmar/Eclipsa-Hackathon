import type { Coordinate, IncidentBBox, IncidentZone, P2SpreadForecast, Priority } from "../../types";

export function priorityFromCategory(category: unknown): Priority {
  const value = String(category || "").toUpperCase();
  if (value.includes("CRIT")) return "Critical";
  if (value.includes("HIGH")) return "High";
  if (value.includes("MEDIUM") || value.includes("MODERATE")) return "Medium";
  return "Low";
}

export function isValidCoordinate(value: unknown): value is Coordinate {
  return (
    Array.isArray(value) &&
    value.length === 2 &&
    Number.isFinite(value[0]) &&
    Number.isFinite(value[1]) &&
    Math.abs(value[0]) <= 90 &&
    Math.abs(value[1]) <= 180
  );
}

function finiteNumber(value: unknown): number | null {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function toBBox(value: any): IncidentBBox | null {
  if (!value || typeof value !== "object") return null;
  const bbox = {
    min_latitude: finiteNumber(value.min_latitude),
    min_longitude: finiteNumber(value.min_longitude),
    max_latitude: finiteNumber(value.max_latitude),
    max_longitude: finiteNumber(value.max_longitude),
  };
  if (Object.values(bbox).some((item) => item === null)) return null;
  if (
    bbox.min_latitude! > bbox.max_latitude! ||
    bbox.min_longitude! > bbox.max_longitude!
  ) {
    return null;
  }
  return bbox as IncidentBBox;
}

/** Maps real persisted P01 incident records to map zones. No geometry is invented. */
export function toIncidentZone(raw: any): IncidentZone | null {
  const latitude = finiteNumber(raw?.latitude ?? raw?.centroid_latitude);
  const longitude = finiteNumber(raw?.longitude ?? raw?.centroid_longitude);
  if (latitude === null || longitude === null) return null;
  const coordinate: Coordinate = [latitude, longitude];
  if (!isValidCoordinate(coordinate)) return null;

  const area = finiteNumber(raw?.estimated_area_km2);
  const frp = finiteNumber(raw?.positive_frp_median_mw);
  return {
    id: String(raw?.incident_id || ""),
    priority: priorityFromCategory(raw?.priority?.priority_category),
    priorityCategory: String(raw?.priority?.priority_category || ""),
    coordinate,
    bbox: toBBox(raw?.bbox),
    observationCount: Number(raw?.observation_count ?? raw?.metrics?.observation_count ?? 0),
    clusterNodeCount: Number(raw?.cluster_node_count ?? raw?.metrics?.cluster_node_count ?? 0),
    firstObservation: String(raw?.start_time_utc || ""),
    lastObservation: String(raw?.end_time_utc || ""),
    estimatedAreaKm2: area,
    status: String(raw?.status || "candidate_incident"),
    frpMedianMw: frp,
    source: String(raw?.source || "FIRMS"),
    sourceDataset: String(raw?.source_dataset || raw?.source || "FIRMS"),
    sourceObservationIds: Array.isArray(raw?.source_observation_ids) ? raw.source_observation_ids.map(String) : [],
  };
}

export function toIncidentZones(items: unknown): IncidentZone[] {
  if (!Array.isArray(items)) return [];
  return items
    .map((item) => toIncidentZone(item))
    .filter((item): item is IncidentZone => item !== null && item.id.length > 0);
}

/** Flattens real P2 forecast geometries into drawable map layers. */
export function toSpreadForecasts(items: unknown): P2SpreadForecast[] {
  if (!Array.isArray(items)) return [];
  const spreads: P2SpreadForecast[] = [];
  for (const item of items) {
    const incidentId = String((item as any)?.incident_id || "");
    const forecasts = (item as any)?.forecasts;
    if (!incidentId || !Array.isArray(forecasts)) continue;
    for (const forecast of forecasts) {
      if (!forecast?.geometry) continue;
      spreads.push({
        incident_id: incidentId,
        horizon_hours: Number(forecast.horizon_hours || 0),
        geometry: forecast.geometry,
        scenario_area_km2: finiteNumber(forecast.scenario_area_km2) ?? undefined,
        status: String(forecast.status || ""),
        source: String((item as any)?.source || (forecast as any)?.source || "P2 FireFuture"),
        generatedAt: String((item as any)?.generated_at_utc || (forecast as any)?.generated_at_utc || ""),
        modelStatus: String(forecast.status || (item as any)?.model_status || ""),
        sourceIncidentId: incidentId,
        observationCount: finiteNumber((item as any)?.p1_observation_count ?? (forecast as any)?.p1_observation_count) ?? undefined,
      });
    }
  }
  return spreads;
}
