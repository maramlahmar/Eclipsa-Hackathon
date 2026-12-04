import { useEffect, useMemo, useState } from "react";
import { Activity, AlertTriangle, ChevronRight, MapPinned, Plane, Radio, Route, ShieldCheck } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { MapPanel } from "../../components/map/MapPanel";
import { FlightEventFeed } from "../../components/simulator/FlightEventFeed";
import { mapPositions } from "../../components/map/mapLocations";
import { assessCandidateDepots, UAV_SIMULATION_CONFIG } from "../uav/missionAssessment";
import { fallbackClusters as clusterData, fallbackDetections as detections } from "../../services/data";
import { p5TelemetrySocket } from "../../services/websocket";
import type { Detection, MapRoute } from "../../types";
import type { FlightEvent, MissionAssessmentRow } from "../uav/types";

function buildFlightEvents(target: Detection, rows: MissionAssessmentRow[], selected: MissionAssessmentRow, feasible: boolean): FlightEvent[] {
  const depotSummary = rows.map((row) => `${row.id}: ${(row.distance * 2).toFixed(0)} km round trip · ${row.reserve.toFixed(0)}% modeled reserve · ${row.feasible ? "passes model" : "NO-GO"}`).join("; ");
  if (!feasible) {
    return [
      { time: "T+00:00", title: "P04 assessment started", detail: `Both candidate depots checked for ${target.region}. ${depotSummary}.`, tone: "info" },
      { time: "T+00:04", title: "NO-GO · no depot passes the model", detail: `Nearest candidate ${selected.id} needs ${(selected.total).toFixed(1)} minutes including the 12 minute inspection; estimated return reserve is below 20%.`, tone: "critical" },
      { time: "T+00:05", title: "Dispatch blocked", detail: "No drone movement was simulated and no alert was delivered. Choose a closer candidate or wait for a newly assessed mission.", tone: "warning" },
    ];
  }
  return [
    { time: "T+00:00", title: "P04 assessment · CONDITIONAL", detail: `${selected.id} is the only candidate that passes the illustrative endurance, wind and reserve checks. Depot status is unverified.`, tone: "info" },
    { time: "T+00:02", title: "Demo mission started", detail: `Atlas-Recon-X1 departs ${selected.id} in this local simulation. This does not control a physical aircraft.`, tone: "success" },
    { time: "T+00:05", title: "Route update · en route", detail: `${target.region} candidate area · ${(selected.distance * 2).toFixed(1)} km round trip · NW wind scenario 24 km/h.`, tone: "info" },
    { time: "T+00:08", title: "Perimeter scan update", detail: `Scenario scan is focused on ${target.region}. The hotspot remains an unconfirmed candidate.`, tone: "warning" },
    { time: "T+00:10", title: "Return leg started", detail: `Inspection waypoint complete. The simulated aircraft is following the planned return path to ${selected.id}.`, tone: "info" },
    { time: "T+00:11", title: "Priority alert added to replay feed", detail: `Internal EOC demo update · ${target.priority.toUpperCase()} · ${target.id}. No public warning or message was sent.`, tone: target.priority === "Critical" ? "critical" : "warning" },
    { time: "T+00:14", title: "Mission report saved locally", detail: `Simulated route complete. Modeled return reserve: ${selected.reserve.toFixed(0)}%. Human authorization remains required.`, tone: "success" },
  ];
}

export function FlightReplayPage({ target, onChooseTarget }: { target: Detection | null; onChooseTarget: () => void }) {
  const assessmentRows = useMemo(() => target ? assessCandidateDepots(target) : [], [target]);
  const assessment = useMemo(() => {
    if (!assessmentRows.length) return null;
    const passing = assessmentRows.filter((row) => row.feasible).sort((a, b) => a.total - b.total);
    const nearest = [...assessmentRows].sort((a, b) => a.distance - b.distance)[0];
    const selected = passing[0] || nearest;
    return { selected, feasible: passing.length > 0 };
  }, [assessmentRows]);
  const events = useMemo(() => target && assessment ? buildFlightEvents(target, assessmentRows, assessment.selected, assessment.feasible) : [], [target, assessmentRows, assessment]);
  const [visibleEvents, setVisibleEvents] = useState(1);
  const [paused, setPaused] = useState(false);
  const [wsStatus, setWsStatus] = useState<"idle"|"connected"|"done"|"error">("idle");
  const [wsFrame, setWsFrame] = useState<any>(null);
  const [simulationElapsedMs, setSimulationElapsedMs] = useState(0);
  const [simulationEvents, setSimulationEvents] = useState<FlightEvent[]>([]);
  const [returnNoticeAdded, setReturnNoticeAdded] = useState(false);
  const allEvents = [...events, ...simulationEvents];
  const launchEvent = events.findIndex((event) => event.title === "Demo mission started");
  const missionStarted = (launchEvent >= 0 && visibleEvents > launchEvent) || wsStatus === "connected" || wsStatus === "done";
  const simulationDurationMs = assessment ? Math.max(8000, Math.min(18000, assessment.selected.total * 220)) : 12000;
  const localProgress = missionStarted && assessment?.feasible ? Math.max(0, Math.min(1, simulationElapsedMs / simulationDurationMs)) : 0;
  const wsProgress = wsFrame?.progress_pct != null ? Math.max(0, Math.min(1, Number(wsFrame.progress_pct) / 100)) : null;
  const simulationProgress = wsProgress ?? localProgress;
  const batteryDrainProgress = Math.min(1, simulationProgress / .67);
  const localBatteryPct = assessment ? Math.max(UAV_SIMULATION_CONFIG.mandatoryReturnReservePct, 100 - batteryDrainProgress * (100 - UAV_SIMULATION_CONFIG.mandatoryReturnReservePct)) : 100;
  const batteryPct = wsFrame?.battery_pct != null ? Number(wsFrame.battery_pct) : localBatteryPct;
  const returnThresholdReached = Boolean(assessment?.feasible && simulationProgress < 1 && batteryPct <= UAV_SIMULATION_CONFIG.mandatoryReturnReservePct);

  useEffect(() => {
    setVisibleEvents(1);
    setPaused(false);
    setSimulationElapsedMs(0);
    setSimulationEvents([]);
    setReturnNoticeAdded(false);
  }, [target?.id]);

  useEffect(() => {
    if (paused || visibleEvents >= allEvents.length) return;
    const timer = window.setTimeout(() => setVisibleEvents((value) => Math.min(allEvents.length, value + 1)), 1500);
    return () => window.clearTimeout(timer);
  }, [allEvents.length, paused, visibleEvents]);

  useEffect(() => {
    if (paused || !missionStarted || !assessment?.feasible || simulationElapsedMs >= simulationDurationMs) return;
    const timer = window.setInterval(() => setSimulationElapsedMs((value) => Math.min(simulationDurationMs, value + 250)), 250);
    return () => window.clearInterval(timer);
  }, [assessment?.feasible, missionStarted, paused, simulationDurationMs, simulationElapsedMs]);

  useEffect(() => {
    if (!returnThresholdReached || returnNoticeAdded) return;
    setReturnNoticeAdded(true);
    setSimulationEvents((current) => [...current, { time: "NOW", title: "Drone returning to depot", detail: "Drone returning to depot — battery reached the required return reserve.", tone: "warning" }]);
    setVisibleEvents((value) => Math.max(value, events.length + 1));
  }, [events.length, returnNoticeAdded, returnThresholdReached]);

  useEffect(() => {
    if (!target) return;
    const ws = p5TelemetrySocket((msg) => {
      if (msg?.type === "telemetry") { setWsStatus("connected"); setWsFrame(msg.frame); }
      if (msg?.type === "done") { setWsStatus("done"); setWsFrame(msg.final || null); }
      if (msg?.type === "error") setWsStatus("error");
    }, () => setWsStatus("error"));
    return () => { try { ws.close(); } catch {} };
  }, [target?.id]);

  if (!target || !assessment) {
    return <div className="page-content subpage-content"><PageHeading eyebrow="OPERATIONS · SIMULATION ONLY" title="Drone route replay" description="Choose a candidate hotspot to assess and preview a drone mission." right={<span className="sample-tag sample-tag-large">NO AIRCRAFT CONNECTION</span>} /><section className="panel flight-empty"><span><Plane size={24} /></span><h2>No candidate selected</h2><p>Select a fire observation from the national map to run the P04 mission check and local route replay.</p><button className="primary-button" onClick={onChooseTarget}><MapPinned size={15} />Choose a candidate on the map</button></section></div>;
  }

  const selected = assessment.selected;
  const targetPoint = mapPositions[target.region] || { x: 62, y: 48 };
  const inspectionPoint = { x: Math.max(8, Math.min(92, targetPoint.x + (targetPoint.x > 72 ? -4 : 4))), y: Math.max(8, Math.min(88, targetPoint.y + 3)) };
  const routePoints = [selected.mapPoint, targetPoint, inspectionPoint, selected.mapPoint];
  const routePhase: NonNullable<MapRoute["phase"]> = !assessment.feasible ? "Preflight" : simulationProgress <= 0 ? "Preflight" : simulationProgress < .34 ? "Outbound" : simulationProgress < .67 ? "Inspection" : simulationProgress < 1 ? "Return" : "Complete";
  const remainingMinutes = Math.max(0, selected.total * (1 - simulationProgress));
  const route = { from: selected.mapPoint, to: selected.mapPoint, waypoints: routePoints, progress: simulationProgress, phase: routePhase, feasible: assessment.feasible };
  const inspectionCoord: [number, number] = [Math.max(19, Math.min(37.2, target.coordinate[0] + 0.03)), Math.max(-8.5, Math.min(11.8, target.coordinate[1] + 0.04))];
  const routePath = { coordinates: [selected.coord, target.coordinate, inspectionCoord, selected.coord] as [number, number][], progress: simulationProgress, feasible: assessment.feasible, phase: routePhase };

  return (
    <div className="page-content subpage-content flight-page">
      <PageHeading eyebrow="OPERATIONS · LOCAL REPLAY" title={`Drone route · ${target.region}`} description={`${target.id} · ${target.priority} candidate · P04 feasibility gate before route progression.`} right={<span className={assessment.feasible ? "flight-status flight-status-conditional" : "flight-status flight-status-blocked"}>{assessment.feasible ? "CONDITIONAL · SIMULATION" : "NO-GO · BLOCKED"}</span>} />
      <div className="flight-status-banner"><Radio size={15} /><span><b>Simulation only.</b> No aircraft is controlled and no public warning is delivered. P04 is decision support, not flight authorization.{wsStatus === "connected" ? " WS telemetry connected (P05)." : wsStatus === "done" ? " WS telemetry completed (P05)." : ""}</span></div>
      <div className="flight-metrics">
        <article><span>Mission phase</span><b>{routePhase}</b><small>Depot → incident → inspection → depot</small></article>
        <article><span>Battery</span><b>{batteryPct.toFixed(0)}%</b><small>P04 reserve {selected.reserve.toFixed(0)}% · threshold {UAV_SIMULATION_CONFIG.mandatoryReturnReservePct}%</small></article>
        <article><span>Route distance</span><b>{(selected.distance * 2).toFixed(1)} km</b><small>Modeled round trip</small></article>
        <article><span>Remaining time</span><b>{remainingMinutes.toFixed(1)} min</b><small>Simulation estimate</small></article>
      </div>
      <div className="flight-layout">
        <section className="panel flight-route-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Route size={16} /></span><h2>Algeria · candidate flight path</h2></div><p>{selected.name} <ChevronRight size={13} /> {target.region} incident <ChevronRight size={13} /> inspection <ChevronRight size={13} /> return</p></div><span className="sample-tag">ATLAS-RECON-X1 · SIMULATED</span></div>
          <div className="flight-map-legend"><span><i className="route-dot route-depot-dot" />Depot / return</span><span><i className="route-dot route-target-dot" />Incident</span><span><i className="route-dot route-inspection-dot" />Inspection</span><span className={assessment.feasible ? "route-state-ok" : "route-state-no"}>{assessment.feasible ? routePhase : "Movement held at depot"}</span></div>
          <MapPanel focus={target.coordinate} selectedDetection={target.id} onDetectionSelect={() => {}} detections={detections} clusters={clusterData} route={route} routePath={routePath} full />
          <FlightEventFeed events={allEvents} visibleEvents={visibleEvents} paused={paused} onPauseToggle={() => setPaused((value) => !value)} onReplay={() => { setVisibleEvents(0); setSimulationElapsedMs(0); setSimulationEvents([]); setReturnNoticeAdded(false); setPaused(false); }} />
        </section>
        <aside className="flight-side-column">
          <section className="panel flight-decision-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><ShieldCheck size={16} /></span><h2>P04 mission decision</h2></div><p>Both candidate depots assessed</p></div><span className={assessment.feasible ? "model-go" : "model-no-go"}>{assessment.feasible ? "CONDITIONAL" : "NO-GO"}</span></div><div className="flight-depot-list">{assessmentRows.map((row) => <div key={row.id} className="flight-depot-row"><div><b>{row.id}</b><small>{row.name} · {(row.distance * 2).toFixed(1)} km round trip</small></div><span className={row.feasible ? "model-go" : "model-no-go"}>{row.feasible ? "GO · model" : "NO-GO"}</span></div>)}</div><div className="flight-decision-note"><AlertTriangle size={14} /><span>{assessment.feasible ? "Model passes with conditions. Depot availability, wind observations and permissions still need operator validation." : "No flight is simulated because neither candidate depot passes the modeled endurance and reserve checks."}</span></div></section>
                    <section className="panel flight-telemetry-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Activity size={16} /></span><h2>Replay telemetry</h2></div><p>{wsStatus === "connected" || wsStatus === "done" ? "Live WS telemetry (P05 backend)" : "Illustrative values — no live link"}</p></div></div><div className="flight-telemetry-grid"><div><span>Mission state</span><b>{assessment.feasible ? routePhase === "Complete" ? "Complete" : routePhase === "Return" ? "Returning to depot" : "In progress" : "Held at depot"}</b></div><div><span>Wind scenario</span><b>NW — {UAV_SIMULATION_CONFIG.windKmh} km/h</b></div><div><span>Position</span><b>{wsFrame?.latitude ? `${Number(wsFrame.latitude).toFixed(4)}, ${Number(wsFrame.longitude).toFixed(4)}` : (routePhase === "Inspection" ? "Inspection waypoint" : routePhase === "Return" ? selected.id + " return leg" : routePhase === "Complete" ? selected.id : routePhase === "Outbound" ? target.region + " outbound" : selected.id)}</b></div><div><span>Route progress</span><b>{wsFrame?.progress_pct != null ? Number(wsFrame.progress_pct).toFixed(0) : (simulationProgress * 100).toFixed(0)}% — {wsFrame?.battery_pct != null ? Number(wsFrame.battery_pct).toFixed(0) : batteryPct.toFixed(0)}% battery</b></div></div>{returnThresholdReached && <div className="flight-return-warning"><AlertTriangle size={14} />Drone returning to depot — battery reached the required return reserve.</div>}</section>
          <button className="secondary-button flight-back-button" onClick={onChooseTarget}><MapPinned size={15} />Choose another candidate</button>
        </aside>
      </div>
    </div>
  );
}
