import { useEffect, useState } from "react";
import { Activity, Layers2, Plane, Route, Shield, ShieldCheck } from "lucide-react";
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
  const decision = cert?.selected_decision || selected?.decision || "—";
  const reasons = Array.isArray(cert?.decision_reasons) ? cert.decision_reasons : [];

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
            <div><b>{incident?.incident_id ? String(incident.incident_id).slice(-16) : "—"}</b><small>{t("common.incident")} (P1)</small></div>
            <div><b>{incident ? `${incidentCoord(incident).lat.toFixed(3)}, ${incidentCoord(incident).lon.toFixed(3)}` : "—"}</b><small>{t("common.target")}</small></div>
            <div><b>{tStatus(decision)}</b><small>{t("common.decision")}</small></div>
            <div><b>{metric(cert?.uav_profile?.max_wind_kmh ?? cert?.uav_profile?.max_wind_speed_kmh, " km/h")}</b><small>{t("common.windLimit")}</small></div>
            <div><b>{metric(cert?.uav_profile?.endurance_min, " min")}</b><small>{t("common.endurance")}</small></div>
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
              <thead><tr><th>{t("common.depot")}</th><th>{t("common.distance")}</th><th>{t("common.wind")}</th><th>{t("common.reserve")}</th><th>{t("common.result")}</th></tr></thead>
              <tbody>
                {rows.length ? rows.map((r: any) => (
                  <tr key={r.depot_id || r.name} className={r.depot_id === cert?.selected_depot_id ? "row-selected" : ""}>
                    <td>{r.depot_name || r.name || r.depot_id}</td>
                    <td>{metric(r.distance_km, " km")}</td>
                    <td>{metric(r.outbound?.wind?.wind_speed_kmh, " km/h")}</td>
                    <td>{metric(r.remaining_energy_pct, "%")}</td>
                    <td>{tStatus(r.decision || "—")}</td>
                  </tr>
                )) : <tr><td colSpan={5}>{t("common.noDataShort")}</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <aside className="mission-side">
        <section className="panel certificate">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>{t("missions.feasibility")}</h2></div></div></div>
          <div className="certificate-grid">
            <div><span>{t("missions.selectedDepot")}</span><b>{selected?.depot_name || selected?.name || selected?.depot_id || "—"}</b></div>
            <div><span>{t("common.decision")}</span><b>{tStatus(decision)}</b></div>
            <div><span>{t("common.reserve")}</span><b>{metric(selected?.remaining_energy_pct, "%")}</b></div>
            <div><span>{t("common.distance")}</span><b>{metric(selected?.distance_km, " km")}</b></div>
          </div>
          {reasons.length > 0 && <div className="audit-list">{reasons.slice(0,6).map((r: any, i: number) => <div className="audit-item" key={i}><b>{typeof r === "string" ? r : (r.message || r.code || JSON.stringify(r))}</b></div>)}</div>}
        </section>
      </aside>
    </div>
  );
}

function MissionCoverage({ incident }: { incident: P1Incident | null }) {
  const { t } = useI18n();
  const [plan, setPlan] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!incident?.incident_id) { setPlan(null); return; }
    let cancelled = false;
    (async () => {
      setLoading(true); setError(null);
      try {
        const { lat, lon } = incidentCoord(incident);
        const d = 0.01;
        const result = await api.p5Plan({
          incident_id: incident.incident_id,
          target_polygon: [[lat-d,lon-d],[lat-d,lon+d],[lat+d,lon+d],[lat+d,lon-d],[lat-d,lon-d]],
          sensor_swath_m: 450,
          overlap: 0.2,
          cruise_speed_kmh: 65,
        });
        if (!cancelled) setPlan(result);
      } catch (e: any) {
        if (!cancelled) setError(e.message || "Unavailable");
      } finally { if (!cancelled) setLoading(false); }
    })();
    return () => { cancelled = true; };
  }, [incident?.incident_id]);

  const coverage = plan?.coverage_pct ?? plan?.plan?.coverage_pct;
  const route = plan?.route ?? plan?.plan?.route ?? [];
  return (
    <div className="mission-module-grid">
      <section className="panel coverage-panel">
        <div className="panel-heading">
          <div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Route size={16} /></span><h2>{t("missions.coverage")}</h2></div></div>
          <span className="sample-tag">{t("common.simulatedLabel")}</span>
        </div>
        <div className="profile-metrics">
          <div><b>{coverage != null ? `${Number(coverage).toFixed(1)}%` : "—"}</b><small>{t("common.coverage")}</small></div>
          <div><b>{Array.isArray(route) ? route.length : "—"}</b><small>{t("common.waypoints")}</small></div>
          <div><b>{plan?.incident_id || plan?.plan?.incident_id || "—"}</b><small>{t("common.incident")} (P1)</small></div>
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
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!incident?.incident_id) { setP6(null); return; }
    let cancelled = false;
    (async () => {
      setError(null);
      try {
        const { lat, lon } = incidentCoord(incident);
        const prev = { mission_id: `MISSION-${String(incident.incident_id).slice(-6)}`, incident_id: incident.incident_id, phase: "IN_FLIGHT", depot_id: "AUTO", target_latitude: lat, target_longitude: lon, battery_pct: 83, wind_speed_kmh: 24, wind_bearing_deg: 315, wind_coverage_status: "ok" };
        const cur = { ...prev, battery_pct: 78 };
        const res = await api.p6Assess({ previous: prev, current: cur, inspection_duration_min: 10 });
        if (!cancelled) setP6(res);
      } catch (e: any) { if (!cancelled) setError(e.message || "Unavailable"); }
    })();
    return () => { cancelled = true; };
  }, [incident?.incident_id]);

  return (
    <div className="mission-module-grid">
      <section className="panel telemetry-panel">
        <div className="panel-heading">
          <div><div className="panel-title-row"><Activity size={16} /><h2>{t("missions.adaptation")}</h2></div></div>
          <span className="sample-tag">{t("common.simulatedLabel")}</span>
        </div>
        <div className="profile-metrics">
          <div><b>{p6?.decision ? tStatus(String(p6.decision)) : "—"}</b><small>{t("common.decision")}</small></div>
          <div><b>{p6?.p4_decision ? tStatus(String(p6.p4_decision)) : "—"}</b><small>P4</small></div>
          <div><b>{p6?.route_regenerated ? t("common.yes") : t("common.no")}</b><small>{t("common.routeRegenerated")}</small></div>
          <div><b>{incident?.incident_id ? String(incident.incident_id).slice(-16) : "—"}</b><small>{t("common.incident")} (P1)</small></div>
        </div>
        {error && <div className="autopilot-actions"><span className="danger-text">{t("common.unavailable")}</span></div>}
        {!incident && <div className="autopilot-actions"><span className="danger-text">{t("common.selectIncident")}</span></div>}
      </section>

      <aside className="mission-side">
        <section className="panel audit-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><Shield size={16} /><h2>{t("common.decision")}</h2></div></div></div>
          <div className="audit-list">
            {Array.isArray(p6?.explanation) && p6.explanation.length ? p6.explanation.map((x: string, i: number) => (
              <div className="audit-item" key={i}><b>{x}</b></div>
            )) : <div className="audit-item"><b>{t("missions.noDecision")}</b></div>}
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

  const selectedIncident = incidents.find((it: any) => String(it?.incident_id) === String(selectedIncidentId)) || null;

  return (
    <div className="page-content subpage-content">
      <PageHeading eyebrow={t("page.missions.eyebrow")} title={t("page.missions.title")} description="" />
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
