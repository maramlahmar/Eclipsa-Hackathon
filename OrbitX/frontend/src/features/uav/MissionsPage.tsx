import { useEffect, useState } from "react";
import { Activity, AlertTriangle, ArrowUpRight, Check, CircleDot, Layers2, Plane, Play, Radio, RefreshCw, Route, Shield, ShieldCheck, Wind } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { candidateDepots } from "./missionData";
import { distanceKm, routeBearing } from "./missionAssessment";
import { api } from "../../services/api";
import type { Coordinate, Mission } from "../../types";

function MissionFeasibility() {
  const [crosswindLimit, setCrosswindLimit] = useState(30);
  const [targetLat, setTargetLat] = useState(36.712);
  const [targetLon, setTargetLon] = useState(4.052);
  const [inspectionMin, setInspectionMin] = useState(10);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cert, setCert] = useState<any | null>(null);

  const target: Coordinate = [targetLat, targetLon];
  const rows = candidateDepots.map((depot) => {
    const distance = distanceKm(depot.coord, target);
    const bearing = routeBearing(depot.coord, target);
    const along = 24 * Math.cos((135 - bearing) * Math.PI / 180);
    const crosswind = Math.abs(24 * Math.sin((135 - bearing) * Math.PI / 180));
    const outbound = distance / Math.max(18, 65 + along) * 60;
    const returning = distance / Math.max(18, 65 - along) * 60;
    const total = outbound + 12 + returning;
    const reserve = Math.max(0, 100 - total / 55 * 100);
    return { ...depot, distance, along, crosswind, outbound, returning, total, reserve, feasible: 24 <= 42 && crosswind <= crosswindLimit && reserve >= 20 };
  });
  const selected = rows[0];

  async function runRealAssessment(incidentId = "INCIDENT", lat = targetLat, lon = targetLon) {
    setLoading(true); setError(null);
    try {
      const result = await api.p4Evaluate({
        incident_id: incidentId,
        target_latitude: lat,
        target_longitude: lon,
        inspection_duration_min: inspectionMin,
        uav_profile: { max_crosswind_kmh: crosswindLimit, crosswind_limit_is_assumption: true },
      });
      setCert(result);
    } catch (e: any) {
      setError(e.message || "Unavailable");
    } finally { setLoading(false); }
  }

  useEffect(() => {
    (async () => {
      try {
        let p1 = await api.p1Incidents?.(10);
        if (!p1 || p1.status !== "ok" || !(p1.items||[]).length) {
          await api.p1Run(1000).catch(()=>{});
          p1 = await api.p1Incidents?.(10);
        }
        const items = (p1?.items || []);
        const chosen = items.find((it:any) => {
          const cat = String(it?.priority?.priority_category || "").toUpperCase();
          return cat.includes("HIGH") || cat.includes("CRITICAL") || cat.includes("MEDIUM");
        }) || items[0];
        if (chosen && (chosen.latitude != null && chosen.longitude != null || chosen.centroid_latitude != null && chosen.centroid_longitude != null)) {
          const lat = Number(chosen.latitude ?? chosen.centroid_latitude);
          const lon = Number(chosen.longitude ?? chosen.centroid_longitude);
          setTargetLat(lat); setTargetLon(lon);
          await runRealAssessment(chosen.incident_id || "P1-INCIDENT", lat, lon);
        } else {
          await runRealAssessment();
        }
      } catch {
        await runRealAssessment();
      }
    })();
  }, []);

  const liveRows = cert?.depots_evaluated || null;
  const liveSelected = cert?.depots_evaluated?.[0] || null;

  return <div className="mission-module-grid"><div className="mission-main"><section className="panel mission-parameters"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Atlas-Recon-X1 — simulation profile</h2></div><p>Candidate incident: Tizi Ouzou — scenario coordinates</p></div><span className="sample-tag">P04 — DRONE GUARDIAN</span></div><div className="profile-metrics"><div><b>55 min</b><small>Maximum endurance</small></div><div><b>65 km/h</b><small>Cruise airspeed</small></div><div><b>450 m</b><small>Sensor swath</small></div><div><b>42 km/h</b><small>Maximum safe wind</small></div><div><b>20%</b><small>Mandatory RTB reserve</small></div></div>
      <div className="crosswind-control"><label>Configured crosswind assumption <b>{crosswindLimit} km/h</b><input type="range" min="10" max="42" value={crosswindLimit} onChange={(event) => setCrosswindLimit(Number(event.target.value))} /></label><small>No manufacturer-certified crosswind limit is defined for this simulation profile.</small></div>
      <div className="form-row"><label>Target lat<input value={targetLat} onChange={(e)=>setTargetLat(Number(e.target.value)||0)} /></label><label>Target lon<input value={targetLon} onChange={(e)=>setTargetLon(Number(e.target.value)||0)} /></label><label>Inspection min<input value={inspectionMin} onChange={(e)=>setInspectionMin(Number(e.target.value)||0)} /></label></div>
      <div className="autopilot-actions">{loading && <span className="sample-tag">ASSESSING MISSION...</span>}{error && <span className="danger-text">Assessment unavailable</span>}{cert && !loading && <span className="sample-tag">ASSESSMENT READY</span>}</div>
      <div className="table-scroll"><table className="feasibility-table"><thead><tr><th>Candidate depot — unverified</th><th>Round trip</th><th>Outbound / inspect / return</th><th>Wind / note</th><th>Reserve</th><th>Model result</th></tr></thead><tbody>{(liveRows || rows).map((row: any) => liveRows ? <tr key={row.depot_id}><td><b>{row.depot_name}</b><small>{row.depot_id}</small></td><td>{(row.distance_km * 2).toFixed(1)} km</td><td>{(row.outbound?.duration_min ?? "-")} / {row.inspection_duration_min} / {(row.return_leg?.duration_min ?? "-")} min</td><td>{row.outbound?.wind?.coverage_status || "-"}{row.outbound?.wind?.headwind_kmh != null ? ` H${row.outbound.wind.headwind_kmh}` : ""}</td><td>{row.remaining_energy_pct ?? "-"}%</td><td><span className={row.decision === "GO" ? "model-go" : "model-no-go"}>{row.decision}</span></td></tr> : <tr key={row.id}><td><b>{row.name}</b><small>{row.id} — {row.coord[0].toFixed(4)}, {row.coord[1].toFixed(4)}</small></td><td>{(row.distance * 2).toFixed(1)} km</td><td>{row.outbound.toFixed(1)} / 12 / {row.returning.toFixed(1)} min</td><td>{Math.max(0,-row.along).toFixed(0)} / {Math.max(0,row.along).toFixed(0)} / {row.crosswind.toFixed(0)} km/h</td><td>{row.reserve.toFixed(0)}%</td><td><span className={row.feasible ? "model-go" : "model-no-go"}>{row.feasible ? "GO — model" : "NO-GO"}</span></td></tr>)}</tbody></table></div><div className="mission-assumption"><Wind size={15} />{cert ? (cert.decision_reasons?.[0] || "Real backend assessment.") : "Wind scenario NW 24 km/h; outbound and return legs evaluated separately. Depot availability is unknown."}</div></section>
      <section className="panel certificate"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>Mission Feasibility</h2></div><p>Decision record — {cert ? "backend P04" : "illustrative scenario"}</p></div><span className="certificate-state">{cert?.selected_decision || (selected.feasible ? "CONDITIONAL" : "NO-GO")}</span></div><div className="certificate-grid"><div><small>Profile / version</small><b>{cert?.uav_profile?.uav_model || "Atlas-Recon-X1"} / {cert?.certificate_version || "1.0"}</b></div><div><small>Target / incident</small><b>{cert ? `${cert.target?.latitude?.toFixed?.(4)}, ${cert.target?.longitude?.toFixed?.(4)} — ${cert.incident_id}` : "Tizi Ouzou — SCN-DEMO-01"}</b></div><div><small>Depots evaluated</small><b>{cert ? cert.depots_evaluated?.map((d:any)=>d.depot_id).join(" + ") : "DEPOT-TIZI + DEPOT-TARF"}</b></div><div><small>Selected candidate</small><b>{cert?.selected_depot_id || selected.id} — unverified</b></div><div><small>Route distance</small><b>{liveSelected ? (liveSelected.distance_km*2).toFixed(1) : (selected.distance * 2).toFixed(1)} km round trip</b></div><div><small>Outbound / inspection / return</small><b>{liveSelected ? `${liveSelected.outbound?.duration_min ?? "-"} / ${liveSelected.inspection_duration_min} / ${liveSelected.return_leg?.duration_min ?? "-"} min` : `${selected.outbound.toFixed(1)} / 12 / ${selected.returning.toFixed(1)} min`}</b></div><div><small>Wind analysis</small><b>{liveSelected ? (liveSelected.outbound?.wind?.note || liveSelected.outbound?.wind?.coverage_status || "n/a") : `${Math.max(0,-selected.along).toFixed(0)} / ${Math.max(0,selected.along).toFixed(0)} / ${selected.crosswind.toFixed(0)} km/h`}</b></div><div><small>Energy / reserve remaining</small><b>{liveSelected ? `${liveSelected.total_energy_pct ?? "-"}% used / ${liveSelected.remaining_energy_pct ?? "-"}% — min ${liveSelected.required_reserve_pct}%` : `${(100-selected.reserve).toFixed(0)}% used / ${selected.reserve.toFixed(0)}% — minimum 20%`}</b></div><div><small>Constraints</small><b>{liveSelected ? (liveSelected.constraints||[]).slice(0,3).map((c:any)=>`${c.name}:${c.passed?"ok":"fail"}`).join(" — ") : `Wind ≤42 — X-wind ≤${crosswindLimit} — reserve ≥20`}</b></div><div><small>Limitations</small><b>{cert?.limitations?.[0] || "Weather simulated — depot authorization unknown"}</b></div></div><div className="human-review"><Shield size={15} /><span>{cert?.human_review_note || "Model feasibility is not flight authorization. Human review of weather, depot status, route and permissions is required."}</span></div></section></div><aside className="panel mission-gate"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Route size={16} /></span><h2>Mission workflow</h2></div><p>P04 gates downstream actions</p></div></div><div className="gate-row"><Check size={14} /><span><b>Candidate selected</b><small>Scenario record</small></span></div><div className="gate-row gate-current"><CircleDot size={14} /><span><b>Feasibility checked</b><small>{cert ? cert.selected_decision : (selected.feasible ? "Model passes; depot unverified" : "No candidate passes")}</small></span></div><div className="gate-row"><CircleDot size={14} /><span><b>P05 route generated</b><small>Coverage tab</small></span></div><div className="gate-row"><CircleDot size={14} /><span><b>P06 simulation</b><small>Rule-first adaptation</small></span></div></aside></div>;
}

function MissionCoverage() {
  const [overlap, setOverlap] = useState(20);
  const [plan, setPlan] = useState<any|null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string|null>(null);
  const spacing = Math.round(450 * (1 - overlap / 100));
  const coverage = plan?.coverage_pct ?? Math.min(97, 91 + Math.round(overlap / 5) * 0.5);

  async function runRealPlan() {
    setLoading(true); setError(null);
    try {
      let inc:any = null;
      try {
        const p1 = await api.p1Incidents?.(10);
        const items = (p1?.items || []);
        inc = items.find((it:any)=>String(it?.priority?.priority_category||'').includes('HIGH')) || items[0] || null;
      } catch {}
      const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? 36.75);
      const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? 3.06);
      const d = 0.01;
      const result = await api.p5Plan({
        incident_id: inc?.incident_id || "INCIDENT",
        target_polygon: [[lat-d,lon-d],[lat-d,lon+d],[lat+d,lon+d],[lat+d,lon-d],[lat-d,lon-d]],
        sensor_swath_m: 450,
        overlap: overlap/100,
        cruise_speed_kmh: 65,
      });
      setPlan(result);
    } catch(e:any){ setError(e.message||"Backend unavailable"); }
    finally{ setLoading(false); }
  }

  useEffect(() => { runRealPlan().catch(()=>{}); }, []);

  return <div className="mission-module-grid"><section className="panel coverage-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Route size={16} /></span><h2>Boustrophedon coverage path</h2></div><p>Repeatable lawnmower route — synthetic target polygon</p></div><span className="sample-tag">P05 — SMARTSWEEP</span></div><div className="coverage-art"><span className="coverage-target-label">Target polygon — {plan ? (plan.target_area_m2/1e6).toFixed(3)+" km² (backend)" : "3.6 km² — demo"}</span><svg viewBox="0 0 760 360" role="img" aria-label="Illustrative Boustrophedon UAV coverage route"><path d="M105 65h540l-16 230H120z" className="coverage-target"/><path d="M142 82v190h65V82h65v190h65V82h65v190h65V82h65v190h65V82h66" className="coverage-route-line"/><circle cx="142" cy="82" r="7" className="coverage-start"/><circle cx="603" cy="82" r="7" className="coverage-end"/><text x="125" y="58">START</text><text x="586" y="58">END</text></svg><span className="coverage-replay-label">Deterministic preview — same inputs produce the same route</span></div><div className="overlap-control"><label>Side overlap <b>{overlap}%</b><input type="range" min="0" max="60" step="5" value={overlap} onChange={(event) => setOverlap(Number(event.target.value))} /></label><span>Spacing formula: S = W × (1 − overlap) = <b>{plan?.route_spacing_m?.toFixed?.(0) ?? spacing} m</b></span></div><div className="autopilot-actions"><button className="primary-button" onClick={runRealPlan} disabled={loading}><Play size={14} />{loading?"Planning...":"Run real P5 plan"}</button>{error && <span className="danger-text">{error}</span>}{plan && <span className="sample-tag">LIVE BACKEND RESULT</span>}</div></section><section className="panel coverage-stats"><div className="panel-heading"><div><div className="panel-title-row"><Activity size={16} /><h2>Coverage report</h2></div><p>{plan ? "Backend P05 result" : "Scenario estimates"}</p></div></div><div className="coverage-percent"><strong>{Number(coverage).toFixed(1)}%</strong><span>planned coverage</span><i><b style={{ width: Math.min(100, Number(coverage)) + "%" }} /></i></div><div><span>Sensor swath</span><b>450 m</b></div><div><span>Overlap</span><b>{overlap}%</b></div><div><span>Line spacing</span><b>{plan?.route_spacing_m?.toFixed?.(0) ?? spacing} m</b></div><div><span>Route length</span><b>{plan ? (plan.route_length_m/1000).toFixed(2)+" km" : "Illustrative estimate"}</b></div><div className="coverage-note"><AlertTriangle size={14} />{plan?.limitations?.[0] || "Terrain, no-fly zones and operational clearance are unavailable."}</div></section></div>;
}

function MissionAutopilot() {
  const [windShift, setWindShift] = useState(false);
  const [incidentExpansion, setIncidentExpansion] = useState(false);
  const [step, setStep] = useState(0);
  const [p6, setP6] = useState<any|null>(null);
  const [p6err, setP6err] = useState<string|null>(null);
  const blocked = windShift;
  const adviceClass = windShift ? "advice-danger" : incidentExpansion ? "advice-review" : "";

  async function runP6() {
    setP6err(null);
    try {
      let inc:any = null;
      try {
        const p1 = await api.p1Incidents?.(10);
        const items = (p1?.items || []);
        inc = items.find((it:any)=>String(it?.priority?.priority_category||'').includes('HIGH')) || items[0] || null;
      } catch {}
      const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? 36.712);
      const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? 4.052);
      const prev = { mission_id:"MISSION-1", incident_id: inc?.incident_id || "INCIDENT", phase:"IN_FLIGHT", depot_id:"DEPOT-TIZI", target_latitude:lat, target_longitude:lon, battery_pct:83, wind_speed_kmh:24, wind_bearing_deg:315, wind_coverage_status:"ok" };
      const cur = { ...prev, wind_speed_kmh: windShift?46:24, target_latitude: incidentExpansion? lat+0.01 : lat, target_longitude: incidentExpansion? lon+0.01 : lon, battery_pct: windShift?76:78 };
      const res = await api.p6Assess({ previous: prev, current: cur, inspection_duration_min: 10 });
      setP6(res);
    } catch(e:any){ setP6err(e.message||"Backend unavailable"); }
  }

  useEffect(() => { runP6().catch(()=>{}); }, []);

  return (
    <div className="mission-module-grid">
      <section className="panel telemetry-panel">
        <div className="panel-heading">
          <div>
            <div className="panel-title-row"><Activity size={16} /><h2>Mission telemetry</h2></div>
            <p>Mission simulation — backend-connected</p>
          </div>
          <span className="sample-tag">P06 — AUTOPILOT</span>
        </div>
        <div className="telemetry-grid">
          <div><small>Mission phase</small><b>{windShift ? "Return to base" : incidentExpansion ? "Route replan" : step ? "Survey pass" : "Ready"}</b></div>
          <div><small>Position</small><b>Position unavailable</b></div>
          <div><small>Speed</small><b>{windShift ? "—" : step || incidentExpansion ? "61 km/h" : "0 km/h"}</b></div>
          <div><small>Battery</small><b>{windShift ? "76%" : incidentExpansion ? "78%" : step ? "83%" : "100%"}</b></div>
          <div><small>Wind</small><b className={windShift ? "danger-text" : "blue-text"}>{windShift ? "46 km/h" : "24 km/h"}</b></div>
          <div><small>Coverage state</small><b>{windShift ? "Paused" : incidentExpansion ? "Route regenerated" : step ? "18%" : "0%"}</b></div>
        </div>
        <div className={"autopilot-advice " + adviceClass}>
          <ShieldCheck size={17} />
          <span>
            <small>RULE-FIRST RECOMMENDATION</small>
            <b>{p6?.decision || (windShift ? "Return to base" : incidentExpansion ? "Replan — operator review" : "Continue within configured limits")}</b>
            <p>{p6?.explanation?.[0] || (windShift
              ? "Wind is above the 42 km/h profile limit. P04 reassessment fails; the safety rule blocks continuation."
              : incidentExpansion
                ? "Material incident growth triggered P04 reassessment. The scenario remains feasible, so P05 regenerated the coverage route; depot status is still unverified."
                : "No material change in this replay. Preserve the return reserve and reassess when conditions change.")}</p>
          </span>
        </div>
        <div className="autopilot-actions">
          <button className="primary-button" onClick={() => setStep((value) => value + 1)} disabled={blocked}><Play size={14} />Advance replay step</button>
          <button className="secondary-button" onClick={() => { setIncidentExpansion(false); setWindShift((value) => !value); }}><Wind size={14} />{windShift ? "Clear wind shift" : "Simulate wind shift"}</button>
          <button className="secondary-button" onClick={() => { setWindShift(false); setIncidentExpansion((value) => !value); }}><Layers2 size={14} />{incidentExpansion ? "Clear expansion" : "Simulate incident expansion"}</button>
          <button className="secondary-button" onClick={() => { setStep(0); setWindShift(false); setIncidentExpansion(false); setP6(null); }}><RefreshCw size={14} />Reset</button>
          {p6 && <span className="sample-tag">ADAPTATION READY</span>}
          {p6 && <span className="sample-tag">LIVE BACKEND RESULT</span>}
          {p6err && <span className="danger-text">{p6err}</span>}
        </div>
      </section>
      <section className="panel adaptation-log">
        <div className="panel-heading">
          <div>
            <div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Layers2 size={16} /></span><h2>Adaptation audit log</h2></div>
            <p>Trigger — state change — decision — explanation</p>
          </div>
        </div>
        <div className="audit-item"><time>T+00:00</time><b>Simulation monitoring started</b><p>Watching mission phase, position, battery, wind and incident updates.</p></div>
        {step > 0 && !blocked && <div className="audit-item"><time>T+00:04</time><b>Telemetry step advanced</b><p>Position, speed, battery and coverage progress updated deterministically.</p><span>Continue — reserve protected</span></div>}
        {p6 && <div className="audit-item"><time>{p6.timestamp_utc || "now"}</time><b>P6 backend decision: {p6.decision}</b><p>{(p6.explanation||[]).join(" ")}</p><span>P4: {p6.p4_decision || "n/a"} {p6.route_regenerated ? "— route regenerated" : ""}</span></div>}
        {incidentExpansion && <>
          <div className="audit-item"><time>T+00:09</time><b>Incident extent changed — material update</b><p>P06 requested a P04 feasibility reassessment for the expanded scenario target.</p></div>
          <div className="audit-item"><time>T+00:09</time><b>P04 reassessment — feasible with conditions</b><p>The modeled mission still meets endurance and reserve checks. Depot availability remains unverified.</p><span>CONDITIONAL — operator review</span></div>
          <div className="audit-item"><time>T+00:10</time><b>P05 coverage route regenerated</b><p>The deterministic coverage path was recalculated for the changed target; gaps remain scenario estimates.</p><span>REPLAN — route changed</span></div>
        </>}
        {windShift && <>
          <div className="audit-item audit-alert"><time>T+00:12</time><b>Wind threshold crossed — 46 km/h</b><p>P06 requested P04 feasibility reassessment. The 42 km/h profile limit is exceeded.</p><span>NO-GO — hard constraint</span></div>
          <div className="audit-item audit-alert"><time>T+00:12</time><b>Return-to-base recommendation</b><p>P04 blocks continuation. P05 route regeneration is skipped because the mission is infeasible.</p><span>Return — reserve protected</span></div>
        </>}
        <div className="websocket-status"><Radio size={14} />Local replay only — no aircraft telemetry connection</div>
      </section>
    </div>
  );
}

export function MissionsPage({ missions }: { missions: Mission[] }) {
  const [tab, setTab] = useState<"P04" | "P05" | "P06">("P04");
  return <div className="page-content subpage-content"><PageHeading eyebrow="OPERATIONS — SIMULATION ONLY" title="UAV mission workflow" description="Feasibility, coverage planning, and mission adaptation." right={<span className="sample-tag sample-tag-large">UAV OPERATIONS</span>} /><div className="module-tabs">{[{ id: "P04" as const, title: "Feasibility", detail: "Drone Guardian" }, { id: "P05" as const, title: "Coverage route", detail: "SmartSweep" }, { id: "P06" as const, title: "Adaptation", detail: "Mission Autopilot" }].map((item) => <button key={item.id} className={tab === item.id ? "module-tab module-tab-active" : "module-tab"} onClick={() => setTab(item.id)}><small>{item.id}</small><b>{item.title}</b><span>{item.detail}</span></button>)}</div>{tab === "P04" && <MissionFeasibility />}{tab === "P05" && <MissionCoverage />}{tab === "P06" && <MissionAutopilot />}<section className="panel mission-history"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Local mission queue</h2><span className="sample-tag">{missions.length} DEMO RECORDS</span></div><p>Scenario records only — no UAV dispatch or hardware control</p></div><span className="sample-tag">AUTO</span></div><div className="missions-table-wrap"><table className="missions-table"><thead><tr><th>Scenario mission</th><th>Target</th><th>Profile</th><th>Objective</th><th>State</th></tr></thead><tbody>{missions.map((mission) => <tr key={mission.id}><td>{mission.name}<small>{mission.id}</small></td><td>{mission.target}</td><td>Atlas-Recon-X1</td><td>{mission.objective}</td><td>SIMULATED — {mission.status.toUpperCase()}</td></tr>)}</tbody></table></div></section></div>;
}
