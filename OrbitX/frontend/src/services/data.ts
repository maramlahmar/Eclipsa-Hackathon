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


export async function loadAlerts(): Promise<any[]> {
  try {
    const res = await api.p3Alerts();
    const items = (res?.items || []).map((a: any, i: number) => {
      const evidence = Array.isArray(a.evidence) ? a.evidence : (a.evidence ? [String(a.evidence)] : []);
      return {
        id: a.alert_id || a.id || `AL-${i+1}`,
        priority: (a.priority_category || a.priority || a.severity || "Medium") as any,
        region: a.region || a.wilaya || a.area_name || a.zone_name || (a.incident_id ? String(a.incident_id) : "Algeria"),
        municipality: a.municipality || a.commune || a.alert_type || a.event_type || a.new_state || "",
        reason: a.trigger_reason || a.reason || a.message || a.summary || a.explanation || a.title || evidence[0] || "Alert",
        count: a.observation_count ?? a.count ?? a.detection_count ?? evidence.length ?? 0,
        latest: (a.timestamp_utc || a.created_at_utc || a.latest || a.last_seen_utc || a.created_at || "-").toString().replace('T',' ').slice(0,16),
        cluster: a.incident_id || a.cluster_id || a.event_id || "-",
      };
    });
    return items.length ? items : (fallbackAlerts as any[]);
  } catch {
    return fallbackAlerts as any[];
  }
}

export { fallbackAlerts, fallbackClusters, fallbackDetections };

