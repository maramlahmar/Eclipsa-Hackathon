import { useEffect, useState } from "react";
import { Activity, Layers2, Plane, Route, Satellite, Shield, ShieldCheck } from "lucide-react";
import { EvidenceBadge, SatelliteEvidencePanel, UavEvidencePanel } from "../../components/map/evidence";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import type { Mission } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function metric(v: any, suffix = "") {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return `${Number.isFinite(n) ? (Math.abs(n) >= 100 ? n.toFixed(0) : n.toFixed(1)) : v}${suffix}`;
}

type P1Incident = any;

function incidentCoord(inc: any) {
  const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? inc?.centroid?.latitude ?? 36.75);
  const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? inc?.centroid?.longitude ?? 3.06);
  return { lat, lon };
}

function IncidentPicker({ incidents, selectedId, onSelect }: { incidents: P1Incident[]; selectedId: string; onSelect: (id: string) => void }) {
  const { t } = useI18n();
  return (
    <label className="spread-control" style={{ minWidth: 280 }}>
      <span>{t("common.incident")} (P1)</span>
      <select value={selectedId} onChange={(e) => onSelect(e.target.value)}>
        <option value="">{t("common.selectIncident")}</option>
        {incidents.map((inc: any) => {
          const id = String(inc?.incident_id || "");
          const p = String(inc?.priority?.priority_category || inc?.priority || "");
          return <option key={id} value={id}>{id}{p ? ` · ${p}` : ""}</option>;
        })}
      </select>
    </label>
  );
}

function MissionFeasibility({ incident }: { incident: P1Incident | null }) {
  const { t, tStatus } = useI18n();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cert, setCert] = useState<any | null>(null);

  useEffect(() => {
    if (!incident?.incident_id) { setCert(null); return; }
    let cancelled = false;
    (async () => {
      setLoading(true); setError(null);
      try {
        const { lat, lon } = incidentCoord(incident);
        const result = await api.p4Evaluate({
          incident_id: incident.incident_id,
          target_latitude: lat,
          target_longitude: lon,
          inspection_duration_min: 10,
          wind_timestamp_utc: (incident as any).start_time_utc || (incident as any).end_time_utc || undefined,
          uav_profile: { crosswind_limit_is_assumption: true },
        });
        if (!cancelled) setCert(result);
      } catch (e: any) {
        if (!cancelled) setError(e.message || "Unavailable");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [incident?.incident_id]);

  const rows = Array.isArray(cert?.depots_evaluated) ? cert.depots_evaluated : [];
  const selected = cert?.selected_depot || rows.find((r: any) => r.depot_id === cert?.selected_depot_id) || rows[0] || null;
  const decision = cert?.selected_decision || selected?.decision || null;
  const reasons = Array.isArray(cert?.decision_reasons) ? cert.decision_reasons : [];
  const wind = selected?.outbound?.wind || null;
  const windSpeed = (wind && wind.wind_speed_kmh != null) ? Number(wind.wind_speed_kmh) : null;
  const windBearing = (wind && wind.wind_bearing_deg != null) ? Number(wind.wind_bearing_deg) : null;
  const maxWind = cert?.uav_profile?.max_safe_wind_kmh ?? null;
  const endurance = cert?.uav_profile?.max_battery_min ?? null;
  const estDuration = selected?.total_duration_min ?? null;
  const reserve = selected?.remaining_energy_pct ?? null;
  const requiredReserve = selected?.required_reserve_pct ?? cert?.uav_profile?.mandatory_rtb_reserve_pct ?? null;
  const windSource = wind?.source_file || (typeof wind?.source === 'string' ? wind.source.split(/[\\/]/).pop() : null) || '-';
  const windGrid = wind?.grid_id ? `${wind.grid_id}${wind.distance_km != null ? ` (${Number(wind.distance_km).toFixed(1)} km)` : ''}` : '-';
  const windTs = wind?.timestamp_utc || cert?.wind?.timestamp_utc || '-';
  const windRow = wind?.source_row_number ?? '-';

  return (
    <div className="mission-module-grid">
      <div className="mission-main">
        <section className="panel mission-parameters">
          <div className="panel-heading">
            <div>
              <div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>{t("missions.missionAssessment")}</h2></div>
            </div>
            <span className="sample-tag">{t("missions.feasibility")}</span>
          </div>
          <div className="profile-metrics">
            <div><b>{incident?.incident_id ? String(incident.incident_id).slice(-16) : "-"}</b><small>{t("common.incident")} (P1)</small></div>
            <div><b>{incident ? `${incidentCoord(incident).lat.toFixed(3)}, ${incidentCoord(incident).lon.toFixed(3)}` : "-"}</b><small>{t("common.target")}</small></div>
            <div><b>{decision ? tStatus(String(decision)) : "-"}</b><small>{t("common.decision")} / Faisabilité</small></div>
            <div><b>{windSpeed != null ? `${windSpeed.toFixed(1)} km/h${windBearing != null ? ` @ ${windBearing.toFixed(0)}°` : ''}` : "-"}</b><small>Vent réel (grille)</small></div>
            <div><b>{maxWind != null ? `${Number(maxWind).toFixed(0)} km/h` : "-"}</b><small>{t("common.windLimit")} (UAV)</small></div>
            <div><b>{endurance != null ? `${Number(endurance).toFixed(0)} min` : "-"}</b><small>{t("common.endurance")} / Autonomie</small></div>
            <div><b>{estDuration != null ? `${Number(estDuration).toFixed(1)} min` : "-"}</b><small>Durée estimée</small></div>
            <div><b>{reserve != null ? `${Number(reserve).toFixed(1)}%` : "-"}{requiredReserve != null ? ` / min ${Number(requiredReserve).toFixed(0)}%` : ''}</b><small>Réserve batterie</small></div>
          </div>
          <div className="audit-list" style={{marginTop:8}}>
            <div className="audit-item"><b>Source vent: {windSource} | grille {windGrid} | row {String(windRow)} | ts {String(windTs)}</b></div>
            <div className="audit-item"><b>Source specs UAV: {cert?.uav_profile?.profile_version || 'organizer-sim-v1'} ({cert?.uav_profile?.uav_model || 'Atlas-Recon-X1'}) — simulation organizer, non certifié constructeur</b></div>
            <div className="audit-item"><b>Calcul: P4 faisabilité (distance/vent/endurance) + comparaison vent réel vs limite UAV. Durée/réserve = estimation calculée (pas télémétrie).</b></div>
          </div>
          <div className="autopilot-actions">
            {loading && <span className="sample-tag">{t("common.loading")}</span>}
            {error && <span className="danger-text">{t("common.unavailable")}</span>}
            {!incident && <span className="danger-text">{t("common.selectIncident")}</span>}
          </div>
        </section>

        <section className="panel candidate-depots">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon green-icon"><Layers2 size={16} /></span><h2>{t("missions.depots")}</h2></div></div></div>
          <div className="table-scroll">
            <table className="feasibility-table">
              <thead><tr><th>{t("common.depot")}</th><th>{t("common.distance")}</th><th>{t("common.wind")}</th><th>{t("common.reserve")}</th><th>Durée est.</th><th>{t("common.result")}</th></tr></thead>
              <tbody>
                {rows.length ? rows.map((r: any) => (
                  <tr key={r.depot_id || r.name} className={r.depot_id === cert?.selected_depot_id ? "row-selected" : ""}>
                    <td>{r.depot_name || r.name || r.depot_id}</td>
                    <td>{metric(r.distance_km, " km")}</td>
                    <td>{metric(r.outbound?.wind?.wind_speed_kmh, " km/h")}</td>
                    <td>{metric(r.remaining_energy_pct, "%")}</td>
                    <td>{metric(r.total_duration_min, " min")}</td>
                    <td>{tStatus(r.decision || "-")}</td>
                  </tr>
                )) : <tr><td colSpan={6}>{t("common.noDataShort")}</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <aside className="mission-side">
        <section className="panel certificate">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>{t("missions.feasibility")}</h2></div></div></div>
          <div className="certificate-grid">
            <div><span>{t("missions.selectedDepot")}</span><b>{selected?.depot_name || selected?.name || selected?.depot_id || "-"}</b></div>
            <div><span>{t("common.decision")}</span><b>{decision ? tStatus(String(decision)) : "-"}</b></div>
            <div><span>Vent réel / Limite</span><b>{windSpeed != null ? `${windSpeed.toFixed(1)}` : "-"} / {maxWind != null ? `${Number(maxWind).toFixed(0)}` : "-"} km/h</b></div>
            <div><span>Autonomie (endurance)</span><b>{endurance != null ? `${Number(endurance).toFixed(0)} min` : "-"}</b></div>
            <div><span>Durée estimée</span><b>{estDuration != null ? `${Number(estDuration).toFixed(1)} min` : "-"}</b></div>
            <div><span>Réserve batterie</span><b>{reserve != null ? `${Number(reserve).toFixed(1)}%` : "-"}{requiredReserve != null ? ` (min ${Number(requiredReserve).toFixed(0)}%)` : ""}</b></div>
            <div><span>{t("common.distance")}</span><b>{metric(selected?.distance_km, " km")}</b></div>
            <div><span>Faisabilité</span><b>{decision ? tStatus(String(decision)) : "-"}</b></div>
          </div>
          {reasons.length > 0 && <div className="audit-list">{reasons.slice(0,6).map((r: any, i: number) => <div className="audit-item" key={i}><b>{typeof r === "string" ? r : (r.message || r.code || JSON.stringify(r))}</b></div>)}</div>}
          <div className="audit-list" style={{marginTop:8}}>
            <div className="audit-item"><small>Vent: organizer grid (primaire). Specs: organizer simulation (non certifié). Aucune télémétrie réelle.</small></div>
          </div>
        </section>
      </aside>
    </div>
  );
}

function MissionCoverage({ incident }: { incident: P1Incident | null }) {
  const { t } = useI18n();
  const [plan, setPlan] = useState<any | null>(null);
  const [p4, setP4] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!incident?.incident_id) { setPlan(null); setP4(null); return; }
    let cancelled = false;
    (async () => {
      setLoading(true); setError(null);
      try {
        const { lat, lon } = incidentCoord(incident);
        const d = 0.01;
        const [result, p4res] = await Promise.all([
          api.p5Plan({
            incident_id: incident.incident_id,
            target_polygon: [[lat-d,lon-d],[lat-d,lon+d],[lat+d,lon+d],[lat+d,lon-d],[lat-d,lon-d]],
            sensor_swath_m: 450,
            overlap: 0.2,
            cruise_speed_kmh: 65,
          }),
          api.p4Evaluate({
            incident_id: incident.incident_id,
            target_latitude: lat,
            target_longitude: lon,
            inspection_duration_min: 10,
            wind_timestamp_utc: (incident as any).start_time_utc || (incident as any).end_time_utc || undefined,
            uav_profile: { crosswind_limit_is_assumption: true },
          }).catch(() => null),
        ]);
        if (!cancelled) { setPlan(result); setP4(p4res); }
      } catch (e: any) {
        if (!cancelled) setError(e.message || "Unavailable");
      } finally { if (!cancelled) setLoading(false); }
    })();
    return () => { cancelled = true; };
  }, [incident?.incident_id]);

  const coverage = plan?.coverage_pct ?? plan?.plan?.coverage_pct;
  const route = plan?.route ?? plan?.plan?.route ?? [];
  const routeLenM = plan?.route_length_m ?? plan?.plan?.route_length_m ?? null;
  const routeKm = routeLenM != null ? Number(routeLenM) / 1000 : null;
  const estMin = plan?.estimated_duration_min ?? plan?.plan?.estimated_duration_min ?? null;
  const missionId = plan?.mission_id || plan?.plan?.mission_id || "-";
  const endurance = p4?.uav_profile?.max_battery_min ?? null;
  const cruise = p4?.uav_profile?.cruise_airspeed_kmh ?? 65;
  const withinEndurance = (estMin != null && endurance != null) ? Number(estMin) <= Number(endurance) : null;

  return (
    <div className="mission-module-grid">
      <section className="panel coverage-panel">
        <div className="panel-heading">
          <div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Route size={16} /></span><h2>{t("missions.coverage")}</h2></div></div>
          <span className="sample-tag">{t("common.simulatedLabel")}</span>
        </div>
        <div className="profile-metrics">
          <div><b>{coverage != null ? `${Number(coverage).toFixed(1)}%` : "-"}</b><small>{t("common.coverage")}</small></div>
          <div><b>{Array.isArray(route) ? route.length : "-"}</b><small>{t("common.waypoints")}</small></div>
          <div><b>{routeKm != null ? `${routeKm.toFixed(2)} km` : "-"}</b><small>Distance route (P5)</small></div>
          <div><b>{estMin != null ? `${Number(estMin).toFixed(1)} min` : "-"}</b><small>Durée estimée (P5)</small></div>
          <div><b>{endurance != null ? `${Number(endurance).toFixed(0)} min` : "-"}</b><small>Autonomie (UAV)</small></div>
          <div><b>{withinEndurance == null ? "-" : (withinEndurance ? "OK" : "DÉPASSE")}</b><small>Autonomie suffisante</small></div>
          <div><b>{missionId}</b><small>mission_id (P5)</small></div>
          <div><b>{incident?.incident_id ? String(incident.incident_id) : "-"}</b><small>{t("common.incident")} (P1)</small></div>
        </div>
        <div className="audit-list" style={{marginTop:8}}>
          <div className="audit-item"><b>Calcul durée: route P5 ({routeKm != null ? routeKm.toFixed(2)+' km' : '-'}) / vitesse croisière {Number(cruise).toFixed(0)} km/h = {estMin != null ? Number(estMin).toFixed(1)+' min' : '-'} (estimation, pas télémétrie).</b></div>
          <div className="audit-item"><b>Specs UAV source: {p4?.uav_profile?.profile_version || 'organizer-sim-v1'} / {p4?.uav_profile?.uav_model || 'Atlas-Recon-X1'} (organizer simulation, non certifié).</b></div>
        </div>
        {loading && <div className="autopilot-actions"><span className="sample-tag">{t("common.loading")}</span></div>}
        {error && <div className="autopilot-actions"><span className="danger-text">{t("common.unavailable")}</span></div>}
        {!incident && <div className="autopilot-actions"><span className="danger-text">{t("common.selectIncident")}</span></div>}
      </section>
    </div>
  );
}

function MissionAutopilot({ incident }: { incident: P1Incident | null }) {
  const { t, tStatus } = useI18n();
  const [p6, setP6] = useState<any | null>(null);
  const [p4, setP4] = useState<any | null>(null);
  const [mission, setMission] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!incident?.incident_id) { setP6(null); setP4(null); setMission(null); return; }
    let cancelled = false;
    (async () => {
      setError(null);
      try {
        const { lat, lon } = incidentCoord(incident);
        const p4res: any = await api.p4Evaluate({
          incident_id: incident.incident_id,
          target_latitude: lat,
          target_longitude: lon,
          inspection_duration_min: 10,
          wind_timestamp_utc: (incident as any).start_time_utc || (incident as any).end_time_utc || undefined,
          uav_profile: { crosswind_limit_is_assumption: true },
        }).catch(() => null);
        if (!cancelled) setP4(p4res);

        const d = 0.01;
        const planReq = { incident_id: incident.incident_id, target_polygon: [[lat - d, lon - d], [lat - d, lon + d], [lat + d, lon + d], [lat + d, lon - d], [lat - d, lon - d]], sensor_swath_m: 450, overlap: 0.2, cruise_speed_kmh: 65 };
        const plan = await api.p5Plan(planReq).catch(() => null);
        const missionId = plan?.mission_id || null;
        const missionRec = missionId ? await api.p5Mission(missionId).catch(() => plan) : plan;
        const sim = missionRec?.simulation ? missionRec : (plan ? await api.p5Simulate(planReq).catch(() => null) : null);
        if (!cancelled) setMission(missionRec || plan || null);

        const selectedDep = p4res?.selected_depot || (Array.isArray(p4res?.depots_evaluated) ? p4res.depots_evaluated[0] : null);
        const wind = selectedDep?.outbound?.wind || null;
        const windSpeed = (wind && wind.coverage_status === 'ok' && wind.wind_speed_kmh != null) ? Number(wind.wind_speed_kmh) : null;
        const windBearing = (wind && wind.coverage_status === 'ok' && wind.wind_bearing_deg != null) ? Number(wind.wind_bearing_deg) : null;
        const windStatus = wind?.coverage_status ? String(wind.coverage_status) : (p4res ? 'missing' : null);
        const depotId = p4res?.selected_depot_id || selectedDep?.depot_id || null;
        const p4Reasons = Array.isArray(p4res?.decision_reasons) ? p4res.decision_reasons : [];

        const prev: any = { mission_id: missionId || `MISSION-${incident.incident_id}`, incident_id: incident.incident_id, phase: "PLANNED", depot_id: depotId, target_latitude: lat, target_longitude: lon, battery_pct: 100, wind_speed_kmh: windSpeed, wind_bearing_deg: windBearing, wind_coverage_status: windStatus };
        const finalFrame = sim?.simulation?.frames?.slice(-1)?.[0];
        const phaseFromFrame: any = finalFrame ? ({ transit: "IN_FLIGHT", scanning: "SCANNING", turn: "SCANNING", complete: "COMPLETED" } as any)[finalFrame.phase] || "COMPLETED" : "PLANNED";
        const cur: any = { ...prev, phase: phaseFromFrame, battery_pct: finalFrame ? finalFrame.battery_pct : (sim?.simulation?.final_battery_pct ?? prev.battery_pct) };
        const missionContext: any = { mission_id: missionId, incident_id: incident.incident_id, phase: cur.phase, battery_pct: cur.battery_pct, depot_id: depotId, target_latitude: lat, target_longitude: lon, wind_speed_kmh: windSpeed, wind_bearing_deg: windBearing, wind_coverage_status: windStatus, mission_status: sim?.status || missionRec?.status || null, simulation_status: sim?.simulation_status || missionRec?.simulation_status || null, p4_decision: p4res?.selected_decision || null, p4_reasons: p4Reasons };

        const res = await api.p6Assess({ previous: prev, current: cur, inspection_duration_min: 10, mission_id: missionId || undefined, mission_context: missionContext }).catch(() => null);
        if (!cancelled) setP6(res ? { ...res, _p4: p4res } : { _p4: p4res, decision: null, explanation: [] });
      } catch (e: any) { if (!cancelled) setError(e?.message || "Unavailable"); }
    })();
    return () => { cancelled = true; };
  }, [incident?.incident_id]);

  const p4Decision = p6?.p4_decision || p4?.selected_decision || p6?._p4?.selected_decision || null;
  const decision = p6?.decision || null;
  const explanation = Array.isArray(p6?.explanation) ? p6.explanation.filter((x: any) => typeof x === 'string' && x.trim() && x !== 'No material change detected; continue mission.') : [];
  const selectedDep = p4?.selected_depot || (Array.isArray(p4?.depots_evaluated) ? p4.depots_evaluated[0] : null);
  const wind = selectedDep?.outbound?.wind || null;
  const windSpeed = wind?.wind_speed_kmh != null ? Number(wind.wind_speed_kmh) : null;
  const windBearing = wind?.wind_bearing_deg != null ? Number(wind.wind_bearing_deg) : null;
  const windGust = wind?.gust_kmh != null ? Number(wind.gust_kmh) : null;
  const windTs = wind?.timestamp_utc || wind?.observation_time || p4?.wind?.timestamp_utc || null;
  const windSource = wind?.source_file || wind?.source_name || wind?.source || p4?.wind?.source_file || null;
  const windDist = wind?.distance_km != null ? Number(wind.distance_km) : (p4?.wind?.distance_km != null ? Number(p4.wind.distance_km) : null);
  const routeKm = mission?.route_length_m != null ? Number(mission.route_length_m) / 1000 : null;
  const estMin = mission?.estimated_duration_min ?? selectedDep?.total_duration_min ?? null;
  const missionId = p6?.mission_id || mission?.mission_id || p4?.incident_id || '-';
  const missionStatus = p6?.mission_status || mission?.status || null;
  const lastEval = p6?.timestamp_utc || p6?.saved_at_utc || null;
  const p4Reasons = Array.isArray(p4?.decision_reasons) ? p4.decision_reasons : [];
  const triggered = (Array.isArray(p6?.trigger_changes) ? p6.trigger_changes : []).filter((c: any) => c && c.severity && c.severity !== 'info');
  const maxBatteryMin = p4?.uav_profile?.max_battery_min != null ? Number(p4.uav_profile.max_battery_min) : null;
  const reservePct = selectedDep?.remaining_energy_pct != null ? Number(selectedDep.remaining_energy_pct) : null;
  const requiredReserve = selectedDep?.required_reserve_pct != null ? Number(selectedDep.required_reserve_pct) : (p4?.uav_profile?.mandatory_rtb_reserve_pct != null ? Number(p4.uav_profile.mandatory_rtb_reserve_pct) : null);
  const estRemainingMin = (maxBatteryMin != null && reservePct != null) ? (maxBatteryMin * reservePct / 100) : null;
  const batteryLevel = 'Unavailable (no real telemetry)';
  const autonomy = (estRemainingMin != null)
    ? `${estRemainingMin.toFixed(1)} min estimated (${reservePct?.toFixed(1)}% reserve, organizer specs + P4 calc; not telemetry)`
    : (maxBatteryMin != null ? `${maxBatteryMin.toFixed(0)} min endurance (spec) — remaining unavailable (no real telemetry)` : 'Unavailable (missing UAV endurance/consumption data)');

  const Row = ({label, value}: {label: string; value: any}) => (
    <div className="audit-item" style={{display:'flex', justifyContent:'space-between', gap:12}}>
      <span style={{opacity:.8}}>{label}</span><b style={{textAlign:'right'}}>{value ?? '-'}</b>
    </div>
  );

  return (
    <div className="mission-module-grid">
      <section className="panel telemetry-panel">
        <div className="panel-heading">
          <div><div className="panel-title-row"><Activity size={16} /><h2>{t("missions.adaptation")}</h2></div></div>
          <span className="sample-tag">{t("common.simulatedLabel")}</span>
        </div>
        <div className="profile-metrics">
          <div><b>{decision ? tStatus(String(decision)) : "-"}</b><small>P5 {t("common.decision")}</small></div>
          <div><b>{p4Decision ? tStatus(String(p4Decision)) : "-"}</b><small>P4 {t("missions.feasibility")}</small></div>
          <div><b>{p6?.route_regenerated ? t("common.yes") : t("common.no")}</b><small>{t("common.routeRegenerated")}</small></div>
          <div><b>{missionStatus ? String(missionStatus) : "-"}</b><small>Mission status</small></div>
        </div>

        <div className="audit-list" style={{marginTop:10}}>
          <Row label="Mission ID" value={missionId} />
          <Row label="Incident (P1)" value={incident?.incident_id || '-'} />
          <Row label="Last evaluation" value={lastEval || '-'} />
          <Row label="P4 decision" value={p4Decision ? tStatus(String(p4Decision)) : '-'} />
          <Row label="P5 final decision" value={decision ? tStatus(String(decision)) : '-'} />
          <Row label="Wind speed" value={windSpeed != null ? `${windSpeed.toFixed(1)} km/h` : 'Unavailable (no organizer wind value for this point/time)'} />
          <Row label="Wind direction" value={windBearing != null ? `${windBearing.toFixed(0)}°` : 'Unavailable'} />
          <Row label="Gusts" value={windGust != null ? `${windGust.toFixed(1)} km/h` : 'Unavailable (not provided by organizer wind grid)'} />
          <Row label="Weather source / timestamp" value={(windSource || windTs) ? `${windSource || 'source unavailable'}${windTs ? ` | ${windTs}` : ''}${windDist != null ? ` | ${windDist.toFixed(1)} km from grid` : ''}` : 'Unavailable'} />
          <Row label="Battery level" value={batteryLevel} />
          <Row label="Remaining autonomy" value={autonomy} />
          <Row label="Planned distance" value={routeKm != null ? `${routeKm.toFixed(2)} km` : 'Unavailable'} />
          <Row label="Estimated duration" value={estMin != null ? `${Number(estMin).toFixed(1)} min (estimated)` : 'Unavailable'} />
        </div>

        {triggered.length > 0 && (
          <div className="audit-list" style={{marginTop:10}}>
            <div className="audit-item"><b>Safety constraints / triggered warnings</b></div>
            {triggered.map((c: any, i: number) => <div className="audit-item" key={i}><b>{String(c.type)} ({String(c.severity)})</b></div>)}
          </div>
        )}

        {(!triggered.length) && <div className="audit-list" style={{marginTop:10}}><div className="audit-item"><span style={{opacity:.8}}>Safety warnings: none triggered by current evidence.</span></div></div>}

        {error && <div className="autopilot-actions"><span className="danger-text">{t("common.unavailable")}</span></div>}
        {!incident && <div className="autopilot-actions"><span className="danger-text">{t("common.selectIncident")}</span></div>}
      </section>

      <aside className="mission-side">
        <section className="panel certificate">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Shield size={16} /></span><h2>{t("missions.auditTrail")}</h2></div></div></div>
          <div className="audit-list">
            <div className="audit-item"><b>P4 feasibility</b></div>
            {p4Reasons.length ? p4Reasons.slice(0,4).map((r:any,i:number)=><div className="audit-item" key={`p4-${i}`}><span>{typeof r==='string'?r:JSON.stringify(r)}</span></div>) : <div className="audit-item"><span>Unavailable</span></div>}
            <div className="audit-item" style={{marginTop:8}}><b>P5 decision rationale</b></div>
            {explanation.length ? explanation.map((x: string, i: number) => (
              <div className="audit-item" key={i}><span>{x}</span></div>
            )) : <div className="audit-item"><span>Unavailable</span></div>}
          </div>
        </section>
      </aside>
    </div>
  );
}

export function MissionsPage({ missions }: { missions: Mission[] }) {
  const { t } = useI18n();
  const [tab, setTab] = useState<"P04" | "P05" | "P06">("P04");
  const [incidents, setIncidents] = useState<P1Incident[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string>("");

  useEffect(() => {
    (async () => {
      try {
        let res = await api.p1Incidents?.(50).catch(() => null);
        let items = (res?.items || []);
        if (!items.length) { await api.p1Run(1000).catch(() => null); res = await api.p1Incidents?.(50).catch(() => null); items = (res?.items || []); }
        setIncidents(items);
        if (!selectedIncidentId && items[0]?.incident_id) setSelectedIncidentId(String(items[0].incident_id));
      } catch {}
    })();
  }, []);


  const [missionEvidence, setMissionEvidence] = useState<{ satellite: any; mission: any; assessment: any; observations: any[] } | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setMissionEvidence(null);
      if (!selectedIncidentId) return;
      try {
        const obsRes: any = await api.p1IncidentObservations?.(String(selectedIncidentId)).catch(() => null);
        const obsItems: any[] = (obsRes?.items || []) as any[];
        const satellites = Array.from(new Set<string>(obsItems.map((o) => String(o?.satellite || "")).filter(Boolean)));
        const sourceFile = Array.from(new Set<string>(obsItems.map((o) => String(o?.source_file || "")).filter(Boolean)))[0] || "";
        const firstObs = obsItems[0]?.acq_datetime_utc || "";
        const lastObs = obsItems[obsItems.length - 1]?.acq_datetime_utc || "";
        const frpMedian = obsItems.length ? Number(obsItems[0]?.frp_mw ?? 0) : null;
        const missionsRes: any = await api.p5Missions?.().catch(() => null);
        const allMissions: any[] = missionsRes?.items || [];
        const incidentMissions = allMissions.filter((m: any) => String(m?.incident_id || "") === String(selectedIncidentId));
        const mission = incidentMissions.length ? incidentMissions.reduce((best: any, m: any) => String(m?.created_at_utc || "") > String(best?.created_at_utc || "") ? m : best, incidentMissions[0]) : null;
        const p6: any = await api.p6Latest?.().catch(() => null);
        if (cancelled) return;
        setMissionEvidence({
          satellite: {
            source: "FIRMS",
            sourceDataset: sourceFile || "FIRMS",
            sourceLabel: sourceFile || "FIRMS",
            satellite: satellites[0] || "FIRMS",
            observationId: String(selectedIncidentId),
            acquiredAt: firstObs,
            latitude: selectedIncident ? Number(selectedIncident.latitude ?? selectedIncident.centroid_latitude ?? 0) : null,
            longitude: selectedIncident ? Number(selectedIncident.longitude ?? selectedIncident.centroid_longitude ?? 0) : null,
            frpMw: frpMedian,
            confidence: obsItems[0]?.confidence_class,
            sourceFile,
          },
          mission,
          assessment: p6?.event || p6,
          observations: obsItems,
        });
      } catch {}
    })();
    return () => { cancelled = true; };
  }, [selectedIncidentId]);

  const selectedIncident = incidents.find((it: any) => String(it?.incident_id) === String(selectedIncidentId)) || null;

  return (
    <div className="page-content subpage-content">
      <PageHeading eyebrow={t("page.missions.eyebrow")} title={t("page.missions.title")} description="" />
      {selectedIncident ? (
        <section className="panel mission-evidence-panel">
          <div className="panel-heading">
            <div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Satellite size={16} /></span><h2>{t("evidence.satToUav")} <EvidenceBadge kind="satellite" /> <EvidenceBadge kind="uav" label={t("evidence.simulated")} /></h2></div><p>{t("evidence.satToUavDesc")}</p></div><span className="sample-tag">{t("evidence.satToUav")}</span></div>
          <div className="mission-evidence-grid">
            <div className="mission-evidence-block">
              <div className="mission-evidence-title">{t("evidence.satelliteEvidence")}</div>
              {missionEvidence ? <SatelliteEvidencePanel source={missionEvidence.satellite?.source} sourceDataset={missionEvidence.satellite?.sourceDataset} sourceLabel={missionEvidence.satellite?.source} observationId={missionEvidence.satellite?.observationId} acquiredAt={missionEvidence.satellite?.acquiredAt} latitude={missionEvidence.satellite?.latitude} longitude={missionEvidence.satellite?.longitude} frpMw={missionEvidence.satellite?.frpMw} confidence={missionEvidence.satellite?.confidence} /> : <div className="alert-empty">{t("common.loading")}</div>}
            </div>
            <div className="mission-evidence-block">
              <div className="mission-evidence-title">{t("evidence.uavEvidence")}</div>
              {missionEvidence ? <UavEvidencePanel source={t("evidence.uav")} missionId={missionEvidence.mission?.mission_id || "-"} incidentId={String(selectedIncidentId)} status={missionEvidence.mission?.status || "SIMULATED"} platform={missionEvidence.mission?.plan?.planning_request?.uav_profile?.uav_model || missionEvidence.mission?.planning_request?.uav_profile?.uav_model || "Atlas-Recon-X1"} latitude={selectedIncident ? Number(selectedIncident.latitude ?? selectedIncident.centroid_latitude ?? 0) : null} longitude={selectedIncident ? Number(selectedIncident.longitude ?? selectedIncident.centroid_longitude ?? 0) : null} sensorSwathM={missionEvidence.mission?.sensor_swath_m ?? missionEvidence.mission?.plan?.sensor_swath_m ?? null} assessment={missionEvidence.assessment} /> : <div className="alert-empty">{t("common.loading")}</div>}
            </div>
          </div>
        </section>
      ) : null}
      <div className="autopilot-actions" style={{ marginBottom: 12, display: 'flex', gap: 12, alignItems: 'end', flexWrap: 'wrap' }}>
        <IncidentPicker incidents={incidents} selectedId={selectedIncidentId} onSelect={setSelectedIncidentId} />
        <span className="sample-tag">{t("map.satObs")} (P1) → UAV ({t("common.simulatedLabel")})</span>
      </div>
      <div className="autopilot-actions" style={{ marginBottom: 12 }}>
        {([{k:"P04",l:t("missions.feasibility")},{k:"P05",l:t("missions.coverage")},{k:"P06",l:t("missions.adaptation")}] as const).map((x) => (
          <button key={x.k} className={tab === x.k ? "primary-button" : "secondary-button"} onClick={() => setTab(x.k)}>{x.l}</button>
        ))}
      </div>
      {tab === "P04" && <MissionFeasibility incident={selectedIncident} />}
      {tab === "P05" && <MissionCoverage incident={selectedIncident} />}
      {tab === "P06" && <MissionAutopilot incident={selectedIncident} />}
    </div>
  );
}
