import { useEffect, useState } from "react";
import { Crosshair, Map, MapPin, Navigation, Plane } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { DetectionDetail } from "../../components/incidents/DetectionDetail";
import { MapPanel } from "../../components/map/MapPanel";
import { toIncidentZones, toSpreadForecasts } from "../../components/map/incidentZones";
import { api } from "../../services/api";
import type { Coordinate, Detection, IncidentZone, MissionRoute, P2SpreadForecast, Priority } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function toPriority(conf?: string | null, frp?: number | null): Priority {
  const c = (conf || "").toLowerCase();
  if (c.includes("high") || (frp ?? 0) >= 30) return "High";
  if (c.includes("nominal") || c.includes("medium") || (frp ?? 0) >= 10) return "Medium";
  if (c.includes("low")) return "Low";
  return "Medium";
}

export function LiveMapPage({ focus, selectedDetection, onDetectionSelect, onSendDrone }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void; onSendDrone: (item: Detection) => void }) {
  const { t, tStatus } = useI18n();
  const [rows, setRows] = useState<Detection[]>([]);
  const [depots, setDepots] = useState<{id:string;name:string;coord:Coordinate}[]>([]);
  const [geofences, setGeofences] = useState<any>(null);
  const [zones, setZones] = useState<IncidentZone[]>([]);
  const [spreads, setSpreads] = useState<P2SpreadForecast[]>([]);
  const [missionRoute, setMissionRoute] = useState<MissionRoute | null>(null);

  useEffect(() => {
    api.firms(300).then((res) => {
      const items = (res?.items || []).map((d: any, i: number) => ({
        id: d.id || `FIRMS-${i + 1}`,
        region: d.source || "FIRMS",
        coordinate: [Number(d.latitude), Number(d.longitude)] as [number, number],
        satellite: d.source || "FIRMS",
        source: d.source || "FIRMS",
        sourceDataset: d.source_file || d.source || "FIRMS",
        sourceRowNumber: d.source_row_number,
        frp: Number(d.frp_mw ?? 0),
        confidence: d.confidence_label || "Unknown",
        brightness: Number(d.brightness ?? d.bright_ti4 ?? 0),
        acquired: d.acq_datetime_utc || "-",
        priority: toPriority(d.confidence_label, d.frp_mw),
      }));
      if (items.length) setRows(items);
    }).catch(() => {});
    api.depots().then((res) => {
      const items = (res?.depots || []).map((d: any) => ({ id: d.depot_id, name: d.name, coord: [Number(d.latitude), Number(d.longitude)] as [number, number] }));
      if (items.length) setDepots(items);
    }).catch(() => {});
    api.geofences().then((res) => { if (res?.type === "FeatureCollection") setGeofences(res); }).catch(() => {});
    api.p1Incidents?.(50).then((r:any)=>{ if(r?.items) setZones(toIncidentZones(r.items)); }).catch(()=>{});
    api.p2LatestForecasts?.().then((r:any)=>{ if(r?.items) setSpreads(toSpreadForecasts(r.items)); }).catch(()=>{});
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res: any = await api.p5Missions?.();
        const items: any[] = Array.isArray(res) ? res : (res?.items || []);
        const candidates = (Array.isArray(items) ? items : [])
          .map((m: any) => ({ mission: m, plan: m?.plan || m }))
          .filter((entry: any) => Array.isArray(entry.plan?.route) && entry.plan.route.length >= 2);
        const sorted = [...candidates].sort((a: any, b: any) => String(b.mission?.created_at_utc || "").localeCompare(String(a.mission?.created_at_utc || "")));
        const best = (sorted.find((c: any) => String(c.mission?.incident_id || c.plan?.incident_id || "").startsWith("P01-")) || sorted[0])?.mission || null;
        if (cancelled) return;
        if (!best) { setMissionRoute(null); return; }
        const plan = best.plan || best;
        const waypoints: any[] = (Array.isArray(plan?.route) ? plan.route : []).filter((w: any) => w && Number.isFinite(Number(w.latitude)) && Number.isFinite(Number(w.longitude)));
        if (waypoints.length < 2) { setMissionRoute(null); return; }
        const coveredAreaM2 = Number(plan?.covered_area_m2 ?? 0);
        const polyRaw = best?.planning_request?.target_polygon;
        const coveragePolygon = Array.isArray(polyRaw)
          ? polyRaw.map((pt: any) => Array.isArray(pt) && pt.length >= 2 ? [Number(pt[0]), Number(pt[1])] as [number, number] : null).filter((pt: any): pt is [number, number] => !!pt && Number.isFinite(pt[0]) && Number.isFinite(pt[1]))
          : [];

        // Resolve real depot (P4 selected depot for this incident) for transit display only.
        let depotId: string | undefined;
        let depotName: string | undefined;
        let depotCoord: [number, number] | undefined;
        try {
          const incidentId = String(best.incident_id || plan.incident_id || "");
          const p1: any = await api.p1Incidents?.(50).catch(() => null);
          const incident = (p1?.items || []).find((it: any) => String(it?.incident_id) === incidentId);
          const lat = Number(incident?.latitude ?? incident?.centroid_latitude ?? waypoints[0]?.latitude);
          const lon = Number(incident?.longitude ?? incident?.centroid_longitude ?? waypoints[0]?.longitude);
          if (Number.isFinite(lat) && Number.isFinite(lon)) {
            const p4: any = await api.p4Evaluate?.({ incident_id: incidentId, target_latitude: lat, target_longitude: lon, inspection_duration_min: 10, uav_profile: { crosswind_limit_is_assumption: true } }).catch(() => null);
            const selected = String(p4?.selected_depot_id || "");
            const depotsRes: any = await api.depots().catch(() => null);
            const dep = (depotsRes?.depots || depotsRes?.items || []).find((d: any) => String(d.depot_id || d.id) === selected) || (depotsRes?.depots || [])[0];
            if (dep) {
              depotId = String(dep.depot_id || dep.id || "");
              depotName = String(dep.name || dep.depot_id || "Depot");
              const dlat = Number(dep.latitude ?? dep.lat);
              const dlon = Number(dep.longitude ?? dep.lon);
              if (Number.isFinite(dlat) && Number.isFinite(dlon)) depotCoord = [dlat, dlon];
            }
          }
        } catch {}

        const route: MissionRoute = {
          missionId: String(best.mission_id || plan.mission_id || ""),
          incidentId: String(best.incident_id || plan.incident_id || ""),
          status: String(best.status || plan.status || "PLANNED"),
          waypoints: waypoints.map((w: any) => ({ seq: Number(w.seq ?? 0), latitude: Number(w.latitude), longitude: Number(w.longitude), kind: String(w.kind || "scan") })),
          coveragePct: plan.coverage_pct != null ? Number(plan.coverage_pct) : null,
          coverageAreaKm2: Number.isFinite(coveredAreaM2) && coveredAreaM2 > 0 ? coveredAreaM2 / 1e6 : null,
          distanceKm: plan.route_length_m != null ? Number(plan.route_length_m) / 1000 : null,
          durationMin: plan.estimated_duration_min != null ? Number(plan.estimated_duration_min) : null,
          windSpeedKmh: best.feasibility_context?.wind_speed_kmh ?? best.wind_speed_kmh ?? null,
          batteryPct: best.simulation?.final_battery_pct ?? best.final_battery_pct ?? null,
          generatedAtUtc: String(plan.generated_at_utc || best.generated_at_utc || ""),
          coveragePolygon: coveragePolygon.length >= 3 ? coveragePolygon : undefined,
          depotId,
          depotName,
          depotCoord,
        };
        setMissionRoute(route);
      } catch { if (!cancelled) setMissionRoute(null); }
    })();
    return () => { cancelled = true; };
  }, []);

  const activeDetection = selectedDetection ? rows.find((item) => item.id === selectedDetection) || null : null;
  return (
    <div className="page-content subpage-content">
      <PageHeading eyebrow={t("page.map.eyebrow")} title={t("page.map.title")} description="" />
      <div className="filter-bar"><span className="sample-tag">{zones.length} {t("map.zonesP01")} · {rows.length} {t("map.thermal")} · {spreads.length} {t("map.predictedSpread")}</span></div>
      <div className="full-map-layout">
        <section className="panel map-panel full-map-card">
          <div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Map size={16} /></span><h2>{t("map.nationalView")}</h2><span className="sample-tag">{zones.length} {t("map.zonesP01")}</span></div><p>{t("map.clickInspect")}</p></div></div>
          <MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={rows} zones={zones} spreads={spreads} onSendDrone={onSendDrone} depots={depots} geofences={geofences} full missionRoute={missionRoute} />
          <div className="map-footer"><span><span className="legend-symbol legend-detection" />{t("evidence.satellite")}</span><span><span className="legend-symbol legend-priority" />{t("map.zonesP01")}</span><span><span className="legend-symbol legend-p2" />{t("evidence.prediction")}</span><span><span className="legend-symbol legend-uav" />{t("evidence.uav")} · {t("evidence.simulated")}</span><span className="map-footer-right"><Navigation size={12} />{t("map.osmProcessed")}</span></div>
        </section>
        <aside className="panel map-details-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Crosshair size={16} /></span><h2>{t("map.selectedObservation")}</h2></div><p>{selectedDetection || t("map.choosePoint")}</p></div></div>
          {activeDetection ? <>
            <DetectionDetail item={activeDetection} />
            <button className="primary-button map-detail-send" onClick={() => onSendDrone(activeDetection)}><Plane size={15} />{t("common.openMission")}</button>
            <small className="map-selection-note">{t("map.simOnlyP4")}</small>
          </> : <div className="empty-detail"><span className="empty-detail-icon"><MapPin size={20} /></span><b>{t("map.choosePoint")}</b><p>{t("map.detailsHere")}</p></div>}
          <div className="map-detail-separator" />
          <div className="layer-summary">
            <div className="section-eyebrow">{t("map.visibleLayers")}</div>
            <div><span className="layer-dot layer-gold" />{t("map.zonesP01")} <b>{zones.length}</b></div>
            <div><span className="layer-dot layer-orange" />{t("evidence.satellite")} <b>{rows.length}</b></div>
            <div><span className="layer-dot layer-violet" />{t("evidence.prediction")} <b>{spreads.length}</b></div>
            <div><span className="layer-dot layer-cyan" />{t("map.depots")} <b>{depots.length}</b></div>
          </div>
          {missionRoute && (
            <>
              <div className="map-detail-separator" />
              <div className="mission-route-summary">
                <div className="section-eyebrow">{t("mission.title")}</div>
                <div className="certificate-grid">
                  <div><span>{t("mission.status")}</span><b><span className={"mission-status mission-status-" + String(missionRoute.status || "").toLowerCase()}>{tStatus(missionRoute.status)}</span></b></div>
                  <div><span>{t("mission.missionId")}</span><b>{missionRoute.missionId}</b></div>
                  <div><span>{t("mission.incident")}</span><b>{missionRoute.incidentId}</b></div>
                  <div><span>{t("mission.distance")}</span><b>{missionRoute.distanceKm != null ? `${Number(missionRoute.distanceKm).toFixed(2)} km` : "—"}</b></div>
                  <div><span>{t("mission.duration")}</span><b>{missionRoute.durationMin != null ? `${Number(missionRoute.durationMin).toFixed(1)} min` : "—"}</b></div>
                  <div><span>{t("mission.wind")}</span><b>{missionRoute.windSpeedKmh != null ? `${Number(missionRoute.windSpeedKmh).toFixed(1)} km/h` : "—"}</b></div>
                  <div><span>{t("mission.battery")}</span><b>{missionRoute.batteryPct != null ? `${Number(missionRoute.batteryPct).toFixed(0)} %` : "—"}</b></div>
                  <div><span>{t("mission.coverage")}</span><b>{missionRoute.coveragePct != null ? `${Number(missionRoute.coveragePct).toFixed(1)} %` : "—"}</b></div>
                </div>
              </div>
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
