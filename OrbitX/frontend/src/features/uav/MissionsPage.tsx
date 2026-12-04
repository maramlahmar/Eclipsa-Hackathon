import { useState } from "react";
import { Activity, AlertTriangle, ArrowUpRight, Check, CircleDot, Layers2, Plane, Play, Radio, RefreshCw, Route, Shield, ShieldCheck, Wind } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { candidateDepots } from "./missionData";
import { distanceKm, routeBearing } from "./missionAssessment";
import type { Coordinate, Mission } from "../../types";

function MissionFeasibility() {
  const [crosswindLimit, setCrosswindLimit] = useState(30);
  const target: Coordinate = [36.712, 4.052];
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
  return <div className="mission-module-grid"><div className="mission-main"><section className="panel mission-parameters"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Atlas-Recon-X1 · simulation profile</h2></div><p>Candidate incident: Tizi Ouzou · scenario coordinates</p></div><span className="sample-tag">P04 · DRONE GUARDIAN</span></div><div className="profile-metrics"><div><b>55 min</b><small>Maximum endurance</small></div><div><b>65 km/h</b><small>Cruise airspeed</small></div><div><b>450 m</b><small>Sensor swath</small></div><div><b>42 km/h</b><small>Maximum safe wind</small></div><div><b>20%</b><small>Mandatory RTB reserve</small></div></div><div className="crosswind-control"><label>Configured crosswind assumption <b>{crosswindLimit} km/h</b><input type="range" min="10" max="42" value={crosswindLimit} onChange={(event) => setCrosswindLimit(Number(event.target.value))} /></label><small>No manufacturer-certified crosswind limit is defined for this simulation profile.</small></div><div className="table-scroll"><table className="feasibility-table"><thead><tr><th>Candidate depot · unverified</th><th>Round trip</th><th>Outbound / inspect / return</th><th>Wind H / T / X</th><th>Reserve</th><th>Model result</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td><b>{row.name}</b><small>{row.id} · {row.coord[0].toFixed(4)}, {row.coord[1].toFixed(4)}</small></td><td>{(row.distance * 2).toFixed(1)} km</td><td>{row.outbound.toFixed(1)} / 12 / {row.returning.toFixed(1)} min</td><td>{Math.max(0,-row.along).toFixed(0)} / {Math.max(0,row.along).toFixed(0)} / {row.crosswind.toFixed(0)} km/h</td><td>{row.reserve.toFixed(0)}%</td><td><span className={row.feasible ? "model-go" : "model-no-go"}>{row.feasible ? "GO · model" : "NO-GO"}</span></td></tr>)}</tbody></table></div><div className="mission-assumption"><Wind size={15} />Wind scenario NW 24 km/h; outbound and return legs evaluated separately. Depot availability is unknown.</div></section>
      <section className="panel certificate"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>Mission Feasibility Certificate</h2></div><p>Decision record · illustrative scenario</p></div><span className="certificate-state">{selected.feasible ? "CONDITIONAL" : "NO-GO"}</span></div><div className="certificate-grid"><div><small>Profile / version</small><b>Atlas-Recon-X1 / 1.0</b></div><div><small>Target / incident</small><b>Tizi Ouzou · SCN-DEMO-01</b></div><div><small>Depots evaluated</small><b>DEPOT-TIZI + DEPOT-TARF</b></div><div><small>Selected candidate</small><b>{selected.id} · unverified</b></div><div><small>Route distance</small><b>{(selected.distance * 2).toFixed(1)} km round trip</b></div><div><small>Outbound / inspection / return</small><b>{selected.outbound.toFixed(1)} / 12 / {selected.returning.toFixed(1)} min</b></div><div><small>Wind analysis · H / T / X</small><b>{Math.max(0,-selected.along).toFixed(0)} / {Math.max(0,selected.along).toFixed(0)} / {selected.crosswind.toFixed(0)} km/h</b></div><div><small>Energy / reserve remaining</small><b>{(100-selected.reserve).toFixed(0)}% used / {selected.reserve.toFixed(0)}% · minimum 20%</b></div><div><small>Constraints</small><b>Wind ≤42 · X-wind ≤{crosswindLimit} · reserve ≥20</b></div><div><small>Limitations</small><b>Weather simulated · depot authorization unknown</b></div></div><div className="human-review"><Shield size={15} /><span>Model feasibility is not flight authorization. Human review of weather, depot status, route and permissions is required.</span></div></section></div><aside className="panel mission-gate"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Route size={16} /></span><h2>Mission workflow</h2></div><p>P04 gates downstream actions</p></div></div><div className="gate-row"><Check size={14} /><span><b>Candidate selected</b><small>Scenario record</small></span></div><div className="gate-row gate-current"><CircleDot size={14} /><span><b>Feasibility checked</b><small>{selected.feasible ? "Model passes; depot unverified" : "No candidate passes"}</small></span></div><div className="gate-row"><CircleDot size={14} /><span><b>P05 route generated</b><small>Coverage tab</small></span></div><div className="gate-row"><CircleDot size={14} /><span><b>P06 simulation</b><small>Rule-first adaptation</small></span></div></aside></div>;
}

function MissionCoverage() {
  const [overlap, setOverlap] = useState(20);
  const spacing = Math.round(450 * (1 - overlap / 100));
  const coverage = Math.min(97, 91 + Math.round(overlap / 5) * 0.5);
  return <div className="mission-module-grid"><section className="panel coverage-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Route size={16} /></span><h2>Boustrophedon coverage path</h2></div><p>Repeatable lawnmower route · synthetic target polygon</p></div><span className="sample-tag">P05 · SMARTSWEEP</span></div><div className="coverage-art"><span className="coverage-target-label">Target polygon · 3.6 km² · demo</span><svg viewBox="0 0 760 360" role="img" aria-label="Illustrative Boustrophedon UAV coverage route"><path d="M105 65h540l-16 230H120z" className="coverage-target"/><path d="M142 82v190h65V82h65v190h65V82h65v190h65V82h65v190h65V82h66" className="coverage-route-line"/><circle cx="142" cy="82" r="7" className="coverage-start"/><circle cx="603" cy="82" r="7" className="coverage-end"/><text x="125" y="58">START</text><text x="586" y="58">END</text></svg><span className="coverage-replay-label">Deterministic preview · same inputs produce the same route</span></div><div className="overlap-control"><label>Side overlap <b>{overlap}%</b><input type="range" min="0" max="60" step="5" value={overlap} onChange={(event) => setOverlap(Number(event.target.value))} /></label><span>Spacing formula: S = W × (1 − overlap) = <b>{spacing} m</b></span></div></section><section className="panel coverage-stats"><div className="panel-heading"><div><div className="panel-title-row"><Activity size={16} /><h2>Coverage report</h2></div><p>Scenario estimates</p></div></div><div className="coverage-percent"><strong>{coverage}%</strong><span>planned coverage</span><i><b style={{ width: coverage + "%" }} /></i></div><div><span>Sensor swath</span><b>450 m</b></div><div><span>Overlap</span><b>{overlap}%</b></div><div><span>Line spacing</span><b>{spacing} m</b></div><div><span>Uncovered gaps</span><b>Illustrative estimate</b></div><div className="coverage-note"><AlertTriangle size={14} />Terrain, no-fly zones and operational clearance are unavailable.</div></section></div>;
}

function MissionAutopilot() {
  const [windShift, setWindShift] = useState(false);
  const [incidentExpansion, setIncidentExpansion] = useState(false);
  const [step, setStep] = useState(0);
  const blocked = windShift;
  const adviceClass = windShift ? "advice-danger" : incidentExpansion ? "advice-review" : "";

  return (
    <div className="mission-module-grid">
      <section className="panel telemetry-panel">
        <div className="panel-heading">
          <div>
            <div className="panel-title-row"><Activity size={16} /><h2>Mission telemetry</h2></div>
            <p>Deterministic simulation · no physical aircraft connection</p>
          </div>
          <span className="sample-tag">P06 · AUTOPILOT</span>
        </div>
        <div className="telemetry-grid">
          <div><small>Mission phase</small><b>{windShift ? "Return to base" : incidentExpansion ? "Route replan" : step ? "Survey pass" : "Ready"}</b></div>
          <div><small>Position</small><b>Scenario replay</b></div>
          <div><small>Speed</small><b>{windShift ? "—" : step || incidentExpansion ? "61 km/h" : "0 km/h"}</b></div>
          <div><small>Battery</small><b>{windShift ? "76%" : incidentExpansion ? "78%" : step ? "83%" : "100%"}</b></div>
          <div><small>Wind</small><b className={windShift ? "danger-text" : "blue-text"}>{windShift ? "46 km/h" : "24 km/h"}</b></div>
          <div><small>Coverage state</small><b>{windShift ? "Paused" : incidentExpansion ? "Route regenerated" : step ? "18%" : "0%"}</b></div>
        </div>
        <div className={"autopilot-advice " + adviceClass}>
          <ShieldCheck size={17} />
          <span>
            <small>RULE-FIRST RECOMMENDATION</small>
            <b>{windShift ? "Return to base" : incidentExpansion ? "Replan · operator review" : "Continue within configured limits"}</b>
            <p>{windShift
              ? "Wind is above the 42 km/h profile limit. P04 reassessment fails; the safety rule blocks continuation."
              : incidentExpansion
                ? "Material incident growth triggered P04 reassessment. The scenario remains feasible, so P05 regenerated the coverage route; depot status is still unverified."
                : "No material change in this replay. Preserve the return reserve and reassess when conditions change."}</p>
          </span>
        </div>
        <div className="autopilot-actions">
          <button className="primary-button" onClick={() => setStep((value) => value + 1)} disabled={blocked}><Play size={14} />Advance replay step</button>
          <button className="secondary-button" onClick={() => { setIncidentExpansion(false); setWindShift((value) => !value); }}><Wind size={14} />{windShift ? "Clear wind shift" : "Simulate wind shift"}</button>
          <button className="secondary-button" onClick={() => { setWindShift(false); setIncidentExpansion((value) => !value); }}><Layers2 size={14} />{incidentExpansion ? "Clear expansion" : "Simulate incident expansion"}</button>
          <button className="secondary-button" onClick={() => { setStep(0); setWindShift(false); setIncidentExpansion(false); }}><RefreshCw size={14} />Reset</button>
        </div>
      </section>
      <section className="panel adaptation-log">
        <div className="panel-heading">
          <div>
            <div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Layers2 size={16} /></span><h2>Adaptation audit log</h2></div>
            <p>Trigger · state change · decision · explanation</p>
          </div>
        </div>
        <div className="audit-item"><time>T+00:00</time><b>Simulation monitoring started</b><p>Watching mission phase, position, battery, wind and incident updates.</p></div>
        {step > 0 && !blocked && <div className="audit-item"><time>T+00:04</time><b>Telemetry step advanced</b><p>Position, speed, battery and coverage progress updated deterministically.</p><span>Continue · reserve protected</span></div>}
        {incidentExpansion && <>
          <div className="audit-item"><time>T+00:09</time><b>Incident extent changed · material update</b><p>P06 requested a P04 feasibility reassessment for the expanded scenario target.</p></div>
          <div className="audit-item"><time>T+00:09</time><b>P04 reassessment · feasible with conditions</b><p>The modeled mission still meets endurance and reserve checks. Depot availability remains unverified.</p><span>CONDITIONAL · operator review</span></div>
          <div className="audit-item"><time>T+00:10</time><b>P05 coverage route regenerated</b><p>The deterministic coverage path was recalculated for the changed target; gaps remain scenario estimates.</p><span>REPLAN · route changed</span></div>
        </>}
        {windShift && <>
          <div className="audit-item audit-alert"><time>T+00:12</time><b>Wind threshold crossed · 46 km/h</b><p>P06 requested P04 feasibility reassessment. The 42 km/h profile limit is exceeded.</p><span>NO-GO · hard constraint</span></div>
          <div className="audit-item audit-alert"><time>T+00:12</time><b>Return-to-base recommendation</b><p>P04 blocks continuation. P05 route regeneration is skipped because the mission is infeasible.</p><span>Return · reserve protected</span></div>
        </>}
        <div className="websocket-status"><Radio size={14} />Local replay only · no aircraft telemetry connection</div>
      </section>
    </div>
  );
}
export function MissionsPage({ missions, onPlan }: { missions: Mission[]; onPlan: () => void }) {
  const [tab, setTab] = useState<"P04" | "P05" | "P06">("P04");
  return <div className="page-content subpage-content"><PageHeading eyebrow="OPERATIONS · SIMULATION ONLY" title="UAV mission workflow" description="Feasibility gates coverage planning and simulated flight adaptation." right={<span className="sample-tag sample-tag-large">NOT A FLIGHT AUTHORIZATION</span>} /><div className="module-tabs">{[{ id: "P04" as const, title: "Feasibility", detail: "Drone Guardian" }, { id: "P05" as const, title: "Coverage route", detail: "SmartSweep" }, { id: "P06" as const, title: "Adaptation", detail: "Mission Autopilot" }].map((item) => <button key={item.id} className={tab === item.id ? "module-tab module-tab-active" : "module-tab"} onClick={() => setTab(item.id)}><small>{item.id}</small><b>{item.title}</b><span>{item.detail}</span></button>)}</div>{tab === "P04" && <MissionFeasibility />}{tab === "P05" && <MissionCoverage />}{tab === "P06" && <MissionAutopilot />}<section className="panel mission-history"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Local mission queue</h2><span className="sample-tag">{missions.length} DEMO RECORDS</span></div><p>Scenario records only · no UAV dispatch or hardware control</p></div><button className="text-link" onClick={onPlan}>Add planning note <ArrowUpRight size={14} /></button></div><div className="missions-table-wrap"><table className="missions-table"><thead><tr><th>Scenario mission</th><th>Target</th><th>Profile</th><th>Objective</th><th>State</th></tr></thead><tbody>{missions.map((mission) => <tr key={mission.id}><td>{mission.name}<small>{mission.id}</small></td><td>{mission.target}</td><td>Atlas-Recon-X1</td><td>{mission.objective}</td><td>SIMULATED · {mission.status.toUpperCase()}</td></tr>)}</tbody></table></div></section></div>;
}
