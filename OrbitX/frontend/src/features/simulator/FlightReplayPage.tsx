import { useEffect, useState } from "react";
import { Activity, ShieldCheck, Route } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { MapPanel } from "../../components/map/MapPanel";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import type { Detection, IncidentCluster, MapRoute } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function toCluster(it: any): IncidentCluster {
  const p = String(it?.priority?.priority_category || "MEDIUM").toUpperCase();
  const priority = p.includes("CRIT") || p.includes("HIGH") ? "High" : p.includes("LOW") ? "Low" : "Medium";
  const lat = Number(it.latitude ?? 0); const lon = Number(it.longitude ?? 0);
  return { id: it.incident_id || "INC", region: String(it.incident_id||"").slice(-8), zone:"", priority: priority as any, confidence:"Medium" as any, detections:Number(it.observation_count||0), count:Number(it.observation_count||0), extent:"", period:"", avgFrp:Number(it.positive_frp_median_mw||0), frp:Number(it.positive_frp_median_mw||0), density:"", status:"Active", window:"", areaKm2:0, center:[lat,lon], coordinate:[lat,lon] } as any;
}

export function FlightReplayPage({ target, onChooseTarget }: { target: Detection | null; onChooseTarget: () => void }) {
  const { t } = useI18n();
  const [detections, setDetections] = useState<Detection[]>([]);
  const [clusters, setClusters] = useState<IncidentCluster[]>([]);
  const [p4, setP4] = useState<any>(null);
  const [p5Plan, setP5Plan] = useState<any>(null);
  const [p5Sim, setP5Sim] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { loadDetections(200).then(setDetections).catch(()=>{}); api.p1Incidents?.(50).then((r:any)=>{ if(r?.items) setClusters(r.items.map(toCluster)); }).catch(()=>{}); }, []);

  useEffect(() => {
    (async () => {
      if (!target) return;
      setLoading(true); setError(null);
      try {
        const lat = Number(target.coordinate[0]); const lon = Number(target.coordinate[1]);
        const p4res = await api.p4Evaluate({ latitude: lat, longitude: lon, incident_id: target.id, priority: target.priority || "HIGH", confidence: 0.7 });
        setP4(p4res);
        const plan = await api.p5Plan({ incident_id: target.id, center_latitude: lat, center_longitude: lon, area_km2: 3, priority: target.priority || "HIGH", wind_bearing_deg: 270 }).catch(()=>null);
        setP5Plan(plan);
        if (plan?.mission_id) { const sim = await api.p5Simulate(plan.mission_id).catch(()=>null); setP5Sim(sim); }
      } catch (e:any) { setError(e?.message || "Unavailable"); }
      finally { setLoading(false); }
    })();
  }, [target?.id]);

  if (!target) {
    return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.flight.eyebrow")} title={t("page.flight.title")} description="" />
      <div className="panel flight-empty"><div className="flight-empty-inner"><span className="flight-empty-icon"><Route size={18} /></span><h2>{t("flight.noObservation")}</h2><p>{t("flight.selectObservation")}</p><button className="primary-button" onClick={onChooseTarget}>{t("common.openMap")}</button></div></div>
    </div>;
  }

  const decision = p4?.selected_decision?.decision || p4?.decision || "-";
  const best = p4?.selected_decision || p4?.candidates?.[0] || null;
  const depotLat = Number(best?.depot_latitude ?? best?.latitude ?? 0);
  const depotLon = Number(best?.depot_longitude ?? best?.longitude ?? 0);
  const routePath = (depotLat && depotLon) ? {
    coordinates: [[depotLat, depotLon], target.coordinate, [depotLat, depotLon]] as [number, number][],
    progress: 1,
    feasible: !(decision === "NO_GO" || decision === "NO-GO"),
    phase: "Complete" as const,
  } : undefined;
  const route: MapRoute | undefined = (depotLat && depotLon) ? {
    from: { x: depotLon, y: depotLat },
    to: { x: target.coordinate[1], y: target.coordinate[0] },
    progress: 1,
    feasible: !(decision === "NO_GO" || decision === "NO-GO"),
    phase: "Complete",
  } : undefined;

  const events = [
    p4 ? { time: "P4", title: "Feasibility assessment", detail: `Decision: ${decision}. ${best?.reason || best?.notes || ""}`, tone: decision === "GO" ? "success" : "warning" } : null,
    p5Plan ? { time: "P5", title: "Coverage plan", detail: `Mission ${p5Plan.mission_id || "-"} planned. Waypoints: ${(p5Plan.waypoints || p5Plan.route?.waypoints || []).length || "-"}.`, tone: "info" } : null,
    p5Sim ? { time: "P5", title: "Simulation", detail: `Status: ${p5Sim.status || p5Sim.state || "completed"}. ${p5Sim.summary || ""}`, tone: "info" } : null,
  ].filter(Boolean) as any[];

  return <div className="page-content subpage-content">
    <PageHeading eyebrow={t("page.flight.eyebrow")} title={t("page.flight.title")} description="" />
    <div className="mission-strip">
      <article><span>{t("flight.decision")}</span><b>{decision}</b><small>{best?.depot_name || best?.depot_id || "-"}</small></article>
      <article><span>{t("common.distance")}</span><b>{best?.distance_km != null ? `${Number(best.distance_km).toFixed(1)} km` : "-"}</b><small>{t("flight.depotToTarget")}</small></article>
      <article><span>{t("common.wind")}</span><b>{best?.wind_speed_kmh != null ? `${Number(best.wind_speed_kmh).toFixed(1)} km/h` : "-"}</b><small>{t("flight.assessmentInput")}</small></article>
      <article><span>{t("common.mission")}</span><b>{p5Plan?.mission_id ? String(p5Plan.mission_id).slice(-12) : "-"}</b><small>{p5Sim?.status || p5Plan?.status || "-"}</small></article>
    </div>
    <div className="flight-layout">
      <section className="panel flight-map-panel">
        <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Route size={16} /></span><h2>{t("flight.missionMap")}</h2></div></div></div>
        <MapPanel focus={target.coordinate} selectedDetection={target.id} onDetectionSelect={() => {}} detections={detections} clusters={clusters} route={route} routePath={routePath} full />
      </section>
      <aside className="flight-side">
        <section className="panel flight-decision-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>{t("flight.assessment")}</h2></div></div></div>
          {loading && <div className="alert-empty">{t("common.loading")}</div>}
          {error && <div className="alert-empty">{error}</div>}
          {!loading && best && <div className="flight-decision">
            <div className="flight-decision-top"><div><span className="flight-decision-label">{t("missions.selectedDepot")}</span><b>{best.depot_name || best.depot_id || "-"}</b></div><span className={"mission-badge " + (decision === "GO" ? "ok" : "warn")}>{decision}</span></div>
            <div className="flight-decision-metrics"><article><span>{t("common.distance")}</span><b>{best.distance_km != null ? Number(best.distance_km).toFixed(1) : "-"} km</b></article><article><span>{t("common.reserve")}</span><b>{best.battery_reserve_pct != null ? Number(best.battery_reserve_pct).toFixed(0) : "-"}%</b></article><article><span>{t("common.feasible")}</span><b>{String(best.feasible ?? "-")}</b></article><article><span>{t("common.score")}</span><b>{best.score != null ? Number(best.score).toFixed(2) : "-"}</b></article></div>
            {best.reason && <p className="flight-decision-note">{best.reason}</p>}
          </div>}
        </section>
        <section className="panel flight-telemetry-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Activity size={16} /></span><h2>{t("flight.events")}</h2></div></div></div>
          <div className="event-feed">{events.map((ev, i) => <div key={i} className={`event-row ${ev.tone || ""}`}><span className="event-time">{ev.time}</span><div><b>{ev.title}</b><p>{ev.detail}</p></div></div>)}
            {!events.length && !loading && <div className="alert-empty">{t("common.noMissionData")}</div>}
          </div>
        </section>
      </aside>
    </div>
  </div>;
}
