import { useEffect, useState } from "react";
import { Activity, Check, Layers2, Plane, Radio, Route, Shield, ShieldCheck, Wind } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import type { Mission } from "../../types";

function metric(v: any, suffix = "") {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return `${Number.isFinite(n) ? (Math.abs(n) >= 100 ? n.toFixed(0) : n.toFixed(1)) : v}${suffix}`;
}

function MissionFeasibility() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cert, setCert] = useState<any | null>(null);
  const [incident, setIncident] = useState<any | null>(null);

  async function run() {
    setLoading(true);
    setError(null);
    try {
      let inc: any = null;
      try {
        const p1 = await api.p1Incidents?.(10);
        const items = (p1?.items || []);
        inc = items.find((it: any) => String(it?.priority?.priority_category || "").toUpperCase().includes("HIGH")) || items[0] || null;
      } catch {}
      if (!inc) {
        try { await api.p1Run(1000); const p1b = await api.p1Incidents?.(10); inc = (p1b?.items || [])[0] || null; } catch {}
      }
      setIncident(inc);
      const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? 36.75);
      const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? 3.06);
      const result = await api.p4Evaluate({
        incident_id: inc?.incident_id || "INCIDENT",
        target_latitude: lat,
        target_longitude: lon,
        inspection_duration_min: 10,
        uav_profile: { crosswind_limit_is_assumption: true },
      });
      setCert(result);
    } catch (e: any) {
      setError(e.message || "Unavailable");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { run().catch(() => {}); }, []);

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
              <div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Mission assessment</h2></div>
            </div>
            <span className="sample-tag">Feasibility</span>
          </div>
          <div className="profile-metrics">
            <div><b>{incident?.incident_id ? String(incident.incident_id).slice(-16) : "—"}</b><small>Incident</small></div>
            <div><b>{incident?.latitude != null ? `${Number(incident.latitude).toFixed(3)}, ${Number(incident.longitude).toFixed(3)}` : "—"}</b><small>Target</small></div>
            <div><b>{decision}</b><small>Decision</small></div>
            <div><b>{metric(cert?.uav_profile?.max_wind_kmh ?? cert?.uav_profile?.max_wind_speed_kmh, " km/h")}</b><small>Wind limit</small></div>
            <div><b>{metric(cert?.uav_profile?.endurance_min, " min")}</b><small>Endurance</small></div>
          </div>
          <div className="autopilot-actions">
            {loading && <span className="sample-tag">LOADING...</span>}
            {error && <span className="danger-text">Unavailable</span>}
          </div>
        </section>

        <section className="panel candidate-depots">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon green-icon"><Layers2 size={16} /></span><h2>Depots</h2></div></div></div>
          <div className="table-scroll">
            <table className="feasibility-table">
              <thead><tr><th>Depot</th><th>Distance</th><th>Wind</th><th>Reserve</th><th>Result</th></tr></thead>
              <tbody>
                {rows.length ? rows.map((r: any) => (
                  <tr key={r.depot_id || r.name} className={r.depot_id === cert?.selected_depot_id ? "row-selected" : ""}>
                    <td>{r.depot_name || r.name || r.depot_id}</td>
                    <td>{metric(r.distance_km, " km")}</td>
                    <td>{metric(r.wind_speed_kmh, " km/h")}</td>
                    <td>{metric(r.battery_reserve_pct, "%")}</td>
                    <td>{r.decision || "—"}</td>
                  </tr>
                )) : <tr><td colSpan={5}>No data</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <aside className="mission-side">
        <section className="panel certificate">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>Feasibility</h2></div></div></div>
          <div className="certificate-grid">
            <div><span>Selected depot</span><b>{selected?.depot_name || selected?.name || selected?.depot_id || "—"}</b></div>
            <div><span>Decision</span><b>{decision}</b></div>
            <div><span>Reserve</span><b>{metric(selected?.battery_reserve_pct, "%")}</b></div>
            <div><span>Distance</span><b>{metric(selected?.distance_km, " km")}</b></div>
          </div>
          {reasons.length > 0 && <div className="audit-list">{reasons.slice(0,6).map((r: any, i: number) => <div className="audit-item" key={i}><b>{typeof r === "string" ? r : (r.message || r.code || JSON.stringify(r))}</b></div>)}</div>}
        </section>
      </aside>
    </div>
  );
}

function MissionCoverage() {
  const [plan, setPlan] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runRealPlan() {
    setLoading(true); setError(null);
    try {
      let inc: any = null;
      try {
        const p1 = await api.p1Incidents?.(10);
        const items = (p1?.items || []);
        inc = items.find((it: any) => String(it?.priority?.priority_category || "").includes("HIGH")) || items[0] || null;
      } catch {}
      const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? 36.75);
      const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? 3.06);
      const d = 0.01;
      const result = await api.p5Plan({
        incident_id: inc?.incident_id || "INCIDENT",
        target_polygon: [[lat-d,lon-d],[lat-d,lon+d],[lat+d,lon+d],[lat+d,lon-d],[lat-d,lon-d]],
        sensor_swath_m: 450,
        overlap: 0.2,
        cruise_speed_kmh: 65,
      });
      setPlan(result);
    } catch (e: any) {
      setError(e.message || "Unavailable");
    } finally { setLoading(false); }
  }

  useEffect(() => { runRealPlan().catch(() => {}); }, []);

  const coverage = plan?.coverage_pct ?? plan?.plan?.coverage_pct;
  const route = plan?.route ?? plan?.plan?.route ?? [];
  return (
    <div className="mission-module-grid">
      <section className="panel coverage-panel">
        <div className="panel-heading">
          <div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Route size={16} /></span><h2>Coverage plan</h2></div></div>
          <span className="sample-tag">Coverage plan</span>
        </div>
        <div className="profile-metrics">
          <div><b>{coverage != null ? `${Number(coverage).toFixed(1)}%` : "—"}</b><small>Coverage</small></div>
          <div><b>{Array.isArray(route) ? route.length : "—"}</b><small>Waypoints</small></div>
          <div><b>{plan?.incident_id || plan?.plan?.incident_id || "—"}</b><small>Incident</small></div>
        </div>
        {loading && <div className="autopilot-actions"><span className="sample-tag">LOADING...</span></div>}
        {error && <div className="autopilot-actions"><span className="danger-text">Unavailable</span></div>}
      </section>
    </div>
  );
}

function MissionAutopilot() {
  const [p6, setP6] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function runP6() {
    setError(null);
    try {
      let inc: any = null;
      try {
        const p1 = await api.p1Incidents?.(10);
        const items = (p1?.items || []);
        inc = items.find((it: any) => String(it?.priority?.priority_category || "").includes("HIGH")) || items[0] || null;
      } catch {}
      const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? 36.712);
      const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? 4.052);
      const prev = { mission_id: "MISSION-1", incident_id: inc?.incident_id || "INCIDENT", phase: "IN_FLIGHT", depot_id: "AUTO", target_latitude: lat, target_longitude: lon, battery_pct: 83, wind_speed_kmh: 24, wind_bearing_deg: 315, wind_coverage_status: "ok" };
      const cur = { ...prev, battery_pct: 78 };
      const res = await api.p6Assess({ previous: prev, current: cur, inspection_duration_min: 10 });
      setP6(res);
    } catch (e: any) { setError(e.message || "Unavailable"); }
  }

  useEffect(() => { runP6().catch(() => {}); }, []);

  return (
    <div className="mission-module-grid">
      <section className="panel telemetry-panel">
        <div className="panel-heading">
          <div><div className="panel-title-row"><Activity size={16} /><h2>Mission adaptation</h2></div></div>
          <span className="sample-tag">Adaptation</span>
        </div>
        <div className="profile-metrics">
          <div><b>{p6?.decision || "—"}</b><small>Decision</small></div>
          <div><b>{p6?.p4_decision || "—"}</b><small>P4</small></div>
          <div><b>{p6?.route_regenerated ? "Yes" : "No"}</b><small>Route regenerated</small></div>
        </div>
        {error && <div className="autopilot-actions"><span className="danger-text">Unavailable</span></div>}
      </section>

      <aside className="mission-side">
        <section className="panel audit-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><Shield size={16} /><h2>Decision</h2></div></div></div>
          <div className="audit-list">
            {Array.isArray(p6?.explanation) && p6.explanation.length ? p6.explanation.map((x: string, i: number) => (
              <div className="audit-item" key={i}><b>{x}</b></div>
            )) : <div className="audit-item"><b>No decision</b></div>}
          </div>
        </section>
      </aside>
    </div>
  );
}

export function MissionsPage({ missions }: { missions: Mission[] }) {
  const [tab, setTab] = useState<"P04" | "P05" | "P06">("P04");
  return (
    <div className="page-content subpage-content">
      <PageHeading eyebrow="OPERATIONS" title="UAV missions" description="" />
      <section className="panel" style={{ marginBottom: 16 }}>
        <div className="panel-heading">
          <div>
            <div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Mission workflow</h2></div>
            <p>Select a step to evaluate feasibility, generate a coverage plan, or assess adaptation.</p>
          </div>
        </div>
        <div className="autopilot-actions">
          {([{k:"P04",l:"Feasibility"},{k:"P05",l:"Coverage plan"},{k:"P06",l:"Adaptation"}] as const).map((t) => (
            <button key={t.k} className={tab === t.k ? "primary-button" : "secondary-button"} onClick={() => setTab(t.k)}>{t.l}</button>
          ))}
        </div>
      </section>
      {tab === "P04" && <MissionFeasibility />}
      {tab === "P05" && <MissionCoverage />}
      {tab === "P06" && <MissionAutopilot />}
    </div>
  );
}
