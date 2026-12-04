import { api } from "./api";
import type { Detection, Priority } from "../types";
import { detections as fallbackDetections, alerts as fallbackAlerts, clusterData as fallbackClusters } from "../features/incidents/scenarioData";

function toPriority(conf?: string | null, frp?: number | null): Priority {
  const c = (conf || "").toLowerCase();
  if (c.includes("high") || (frp ?? 0) >= 30) return "High";
  if (c.includes("nominal") || c.includes("medium") || (frp ?? 0) >= 10) return "Medium";
  if (c.includes("low")) return "Low";
  return "Medium";
}

let cache: { detections?: Detection[]; depots?: any[]; geofences?: any[] } = {};

export async function loadDetections(limit = 200): Promise<Detection[]> {
  if (cache.detections) return cache.detections;
  try {
    const res = await api.firms(limit);
    const items = (res?.items || []).map((d: any, i: number) => ({
      id: d.id || `FIRMS-${i + 1}`,
      region: d.admin_area || d.source || "Algeria",
      coordinate: [Number(d.latitude), Number(d.longitude)] as [number, number],
      satellite: d.source || "FIRMS",
      frp: Number(d.frp_mw ?? 0),
      confidence: d.confidence_label || "Unknown",
      brightness: Number(d.brightness ?? d.bright_ti4 ?? 0),
      acquired: d.acq_datetime_utc || "-",
      priority: toPriority(d.confidence_label, d.frp_mw),
    }));
    if (items.length) { cache.detections = items; return items; }
  } catch {}
  return fallbackDetections;
}

export async function loadDepots() {
  if (cache.depots) return cache.depots;
  try { const res = await api.depots(); const items = (res?.depots || []).map((d:any)=>({id:d.depot_id,name:d.name,coord:[Number(d.latitude),Number(d.longitude)]})); if(items.length){cache.depots=items; return items;} } catch {}
  return [];
}

export async function loadGeofences() {
  if (cache.geofences) return cache.geofences;
  try { const res = await api.geofences(); const items = res?.geofences || res?.features || []; if(items.length){cache.geofences=items; return items;} } catch {}
  return [];
}

export { fallbackAlerts, fallbackClusters, fallbackDetections };
