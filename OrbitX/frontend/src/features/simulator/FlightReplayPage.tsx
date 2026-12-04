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
  const lat = Number(it.latitude ?? it.centroid_latitude ?? 0); const lon = Number(it.longitude ?? it.centroid_longitude ?? 0);
  return { id: it.incident_id || "INC", region: String(it.incident_id||"").slice(-8), zone:"", priority: priority as any, confidence:"Medium" as any, detections:Number(it.observation_count||0), count:Number(it.observation_count||0), extent:"", period:"", avgFrp:Number(it.positive_frp_median_mw||0), frp:Number(it.positive_frp_median_mw||0), density:"", status:"Active", window:"", areaKm2:0, center:[lat,lon], coordinate:[lat,lon] } as any;
}

function distanceKm(a: [number, number], b: [number, number]) {
  const R = 6371;
  const dLat = (b[0]-a[0]) * Math.PI/180;
  const dLon = (b[1]-a[1]) * Math.PI/180;
  const la1 = a[0]*Math.PI/180, la2 = b[0]*Math.PI/180;
  const x = Math.sin(dLat/2)**2 + Math.cos(la1)*Math.cos(la2)*Math.sin(dLon/2)**2;
  return 2*R*Math.asin(Math.sqrt(x));
}

export function FlightReplayPage({ target, onChooseTarget }: { target: Detection | null; onChooseTarget: () => void }) {
  const { t, tStatus } = useI18n();
  const [detections, setDetections] = useState<Detection[]>([]);
  const [clusters, setClusters] = useState<IncidentCluster[]>([]);
  const [p1Items, setP1Items] = useState<any[]>([]);
  const [linkedIncident, setLinkedIncident] = useState<any>(null);
  const [p4, setP4] = useState<any>(null);
  const [p5Plan, setP5Plan] = useState<any>(null);
  const [p5Sim, setP5Sim] = useState<any>(null);
  const [depots, setDepots] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { loadDetections(200).then(setDetections).catch(()=>{}); api.p1Incidents?.(50).then((r:any)=>{ const items=r?.items||[]; setP1Items(items); setClusters(items.map(toCluster)); }).catch(()=>{}); api.depots().then((r:any)=>setDepots(r?.items||[])).catch(()=>{}); }, []);

  useEffect(() => {
    (async () => {
      if (!target) return;
      setLoading(true); setError(null);
      try {
        const lat = Number(target.coordinate[0]); const lon = Number(target.coordinate[1]);
        // Link satellite observation to nearest P1 incident (canonical incident_id)
        let inc: any = null;
        if (p1Items.length) {
          inc = p1Items.reduce((best: any, it: any) => {
            const c: [number, number] = [Number(it.latitude ?? it.centroid_latitude ?? 0), Number(it.longitude ?? it.centroid_longitude ?? 0)];
            if (!best) return it;
            const bc: [number, number] = [Number(best.latitude ?? best.centroid_latitude ?? 0), Number(best.longitude ?? best.centroid_longitude ?? 0)];
            return distanceKm([lat,lon], c) < distanceKm([lat,lon], bc) ? it : best;
          }, null);
        }
        setLinkedIncident(inc);
        const incidentId = inc?.incident_id || target.id;
        const p4res = await api.p4Evaluate({ incident_id: incidentId, target_latitude: lat, target_longitude: lon, inspection_duration_min: 10, uav_profile: { crosswind_limit_is_assumption: true } });
        setP4(p4res);
        const d = 0.01;
        const planReq = { incident_id: incidentId, target_polygon: [[lat-d,lon-d],[lat-d,lon+d],[lat+d,lon+d],[lat+d,lon-d],[lat-d,lon-d]], sensor_swath_m: 450, overlap: 0.2, cruise_speed_kmh: 65 };
        const plan = await api.p5Plan(planReq).catch(()=>null);
        setP5Plan(plan);
        if (plan?.mission_id || plan?.plan) { const sim = await api.p5Simulate(planReq).catch(()=>null); setP5Sim(sim); }
      } catch (e:any) { setError(e?.message || "Unavailable"); }
      finally { setLoading(false); }
    })();
  }, [target?.id, p1Items.length]);

  if (!target) {
    return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.flight.eyebrow")} title={t("page.flight.title")} description="" />
      <div className="panel flight-empty"><div className="flight-empty-inner"><span className="flight-empty-icon"><Route size={18} /></span><h2>{t("flight.noObservation")}</h2><p>{t("flight.selectObservation")}</p><button className="primary-button" onClick={onChooseTarget}>{t("common.openMap")}</button></div></div>
    </div>;
  }

  const rows = Array.isArray(p4?.depots_evaluated) ? p4.depots_evaluated : [];
  const best = rows.find((r: any) => r.depot_id === p4?.selected_depot_id) || rows[0] || null;
  const decision = p4?.selected_decision || best?.decision || "-";
  const depotInfo = depots.find((d: any) => d.depot_id === best?.depot_id) || null;
  const depotLat = Number(depotInfo?.latitude ?? depotInfo?.lat ?? 0);
  const depotLon = Number(depotInfo?.longitude ?? depotInfo?.lon ?? 0);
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
    { time: "SAT", title: t("map.satObs"), detail: `${target.id} · ${target.region || "-"} · ${target.coordinate[0].toFixed(3)}, ${target.coordinate[1].toFixed(3)}`, tone: "info" },
    linkedIncident ? { time: "P1", title: t("common.incident") + " (P1)", detail: `${linkedIncident.incident_id || "-"} · ${t("common.priority")}: ${tStatus(String(linkedIncident?.priority?.priority_category || "-"))}`, tone: "info" } : null,
    p4 ? { time: "P4", title: t("missions.feasibility"), detail: `${t("common.decision")}: ${tStatus(String(decision))}. ${best?.reason || best?.notes || ""}`, tone: decision === "GO" ? "success" : "warning" } : null,
    p5Plan ? { time: "P5", title: t("missions.coverage"), detail: `${t("common.mission")}: ${p5Plan.mission_id || "-"} (${t("common.simulatedLabel")})`, tone: "info" } : null,
    p5Sim ? { time: "P5", title: t("common.simulatedLabel"), detail: `${t("common.status")}: ${tStatus(String(p5Sim.status || p5Sim.state || "completed"))}`, tone: "info" } : null,
  ].filter(Boolean) as any[];

  return <div className="page-content subpage-content">
    <PageHeading eyebrow={t("page.flight.eyebrow")} title={t("page.flight.title")} description="" />
    <div className="mission-strip">
      <article><span>{t("flight.decision")}</span><b>{tStatus(String(decision))}</b><small>{best?.depot_name || best?.depot_id || "-"}</small></article>
      <article><span>{t("common.distance")}</span><b>{best?.distance_km != null ? `${Number(best.distance_km).toFixed(1)} km` : "-"}</b><small>{t("flight.depotToTarget")}</small></article>
      <article><span>{t("common.incident")} (P1)</span><b>{linkedIncident?.incident_id ? String(linkedIncident.incident_id).slice(-16) : "-"}</b><small>{t("map.satObs")}: {target.id}</small></article>
      <article><span>{t("common.mission")}</span><b>{p5Plan?.mission_id ? String(p5Plan.mission_id).slice(-12) : "-"}</b><small>{t("common.simulatedLabel")}</small></article>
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
            <div className="flight-decision-top"><div><span className="flight-decision-label">{t("missions.selectedDepot")}</span><b>{best.depot_name || best.depot_id || "-"}</b></div><span className={"mission-badge " + (decision === "GO" ? "ok" : "warn")}>{tStatus(String(decision))}</span></div>
            <div className="flight-decision-metrics"><article><span>{t("common.distance")}</span><b>{best.distance_km != null ? Number(best.distance_km).toFixed(1) : "-"} km</b></article><article><span>{t("common.reserve")}</span><b>{best.remaining_energy_pct != null ? Number(best.remaining_energy_pct).toFixed(0) : "-"}%</b></article><article><span>{t("common.wind")}</span><b>{best.outbound?.wind?.wind_speed_kmh != null ? Number(best.outbound.wind.wind_speed_kmh).toFixed(1) : "-"} km/h</b></article><article><span>{t("common.score")}</span><b>{tStatus(String(best.decision || "-"))}</b></article></div>
            {Array.isArray(p4?.decision_reasons) && p4.decision_reasons.length > 0 && <p className="flight-decision-note">{p4.decision_reasons[0]}</p>}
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
