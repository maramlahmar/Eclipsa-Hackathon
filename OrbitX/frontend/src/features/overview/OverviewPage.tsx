import { useEffect, useState } from "react";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import { Activity, AlertTriangle, ArrowUpRight, Database, Flame, MapPinned, MapPin, Plane, Plus, Satellite, ShieldCheck, X } from "lucide-react";
import { AlertCard } from "../../components/alerts/AlertCard";
import { MapPanel } from "../../components/map/MapPanel";
import { MetricCard } from "../../components/dashboard/MetricCard";
import { PageHeading } from "../../components/layout/PageHeading";
import { sortByPriority } from "../incidents/priority";
import { fallbackAlerts as alerts, fallbackClusters as clusterData, fallbackDetections as detections } from "../../services/data";
import { OverviewCharts } from "./OverviewCharts";
import type { AlertItem, AppPage, Detection, Mission, Priority } from "../../types";

export function OverviewPage({ missions, focus, selectedDetection, selectedAlert, onDetectionSelect, onAlertSelect, onSendDrone, onPlanAlert, onContactAuthorities, onClearSelection, onPageChange }: {
  missions: Mission[];
  focus: Detection["coordinate"] | null;
  selectedDetection: string | null;
  selectedAlert: string | null;
  onDetectionSelect: (item: Detection) => void;
  onAlertSelect: (item: AlertItem) => void;
  onSendDrone: (item: Detection) => void;
  onPlanAlert: (item: AlertItem) => void;
  onContactAuthorities: (item: AlertItem) => void;
  onClearSelection: () => void;
  onPageChange: (page: AppPage) => void;
}) {
  const [showPreviewNotice, setShowPreviewNotice] = useState(true);
  const [alertPriority, setAlertPriority] = useState<Priority | "All">("All");
  const [live, setLive] = useState<any>(null);
  const [mapDetections, setMapDetections] = useState(detections);
  const [mapGeofences, setMapGeofences] = useState<any>(null);
  const [chainStatus, setChainStatus] = useState<any>(null);
  const [chainBusy, setChainBusy] = useState(false);
  useEffect(() => { Promise.all([api.dataStatus().catch(()=>null), api.firms(5).catch(()=>null), api.geofences().catch(()=>null), api.depots().catch(()=>null)]).then(([status, firms, geofences, depots]) => { setLive({status,firms,geofences,depots}); if (geofences?.type === "FeatureCollection") setMapGeofences(geofences); }); loadDetections(200).then(setMapDetections); }, []);

  async function runChain() {
    setChainBusy(true);
    try {
      const p1 = await api.p1Run(1000);
      const p2 = await api.p2ForecastFromP1(5);
      const p3 = await api.p3EvaluateFromP1(10);
      setChainStatus({ p1: p1?.incident_count ?? p1?.count ?? 0, p2: p2?.count ?? 0, p3: p3?.alerts_created ?? 0, p3Total: p3?.total_alerts_stored ?? 0 });
    } catch (e: any) {
      setChainStatus({ error: e?.message || "Chain failed" });
    } finally {
      setChainBusy(false);
    }
  }
  const criticalCount = clusterData.filter((item) => item.priority === "Critical").length;
  const highCount = clusterData.filter((item) => item.priority === "High").length;
  const activeMissionCount = missions.filter((item) => item.status === "In progress").length;
  const visibleAlerts = sortByPriority(alerts.filter((item) => alertPriority === "All" || item.priority === alertPriority));
  const detectionCount = live?.firms?.total_available ?? detections.length;
  const geofenceCount = live?.geofences?.geofences?.length ?? 0;
  const depotCount = live?.depots?.depots?.length ?? 0;

  return (
    <div className="page-content overview-content">
      {showPreviewNotice && <div className="preview-banner"><span className="preview-banner-icon"><Activity size={15} /></span><span><b>Design preview</b><i />Illustrative values and map points · No live satellite feed connected</span><button onClick={() => setShowPreviewNotice(false)} aria-label="Dismiss design preview notice"><X size={14} /></button></div>}
      <PageHeading eyebrow="Unified EOC - Algeria" title="National operations overview" description="Review candidate incidents, spread scenarios, event alerts, and UAV mission safety." right={<div style={{display:"flex",gap:8,alignItems:"center"}}><button className="export-button" onClick={runChain} disabled={chainBusy}>{chainBusy ? "Running chain..." : "Run P1->P2->P3"}</button><span className="sample-tag sample-tag-large">{live?.status?.data_ready ? "PROCESSED DATA CONNECTED" : "SCENARIO REPLAY - NOT LIVE"}</span></div>} />
      {chainStatus && <div className="scenario-banner"><Activity size={16} /><b>Chain result</b><span>{chainStatus.error ? chainStatus.error : `P1 clusters: ${chainStatus.p1} | P2 forecasts: ${chainStatus.p2} | P3 alerts created: ${chainStatus.p3} (total ${chainStatus.p3Total})`}</span></div>}
      <div className="metric-grid">
        <MetricCard title="Active incidents" value={String(clusterData.length).padStart(2, "0")} note="Scenario candidates · review required" icon={Flame} />
        <MetricCard title="Thermal observations" value={String(detections.length).padStart(2, "0")} note="Satellite records · unconfirmed" icon={Satellite} />
        <MetricCard title="Areas at risk" value={String(criticalCount + highCount).padStart(2, "0")} note={`${criticalCount} critical · ${highCount} high`} icon={AlertTriangle} />
        <MetricCard title="Active UAV missions" value={String(activeMissionCount).padStart(2, "0")} note="Simulated · no aircraft link" icon={Plane} />
      </div>
      <div className="primary-grid">
        <section className="panel map-panel">
          <div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>National situation map</h2></div><p>Algeria <span className="title-separator">·</span> Thermal observations and candidate incidents</p></div><button className="panel-action" onClick={() => onPageChange("map")}>Open map <ArrowUpRight size={14} /></button></div>
          <MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={mapDetections} clusters={clusterData} onSendDrone={onSendDrone} onClearSelection={onClearSelection} geofences={mapGeofences} />
          <div className="map-footer"><span><span className="legend-symbol legend-detection" />Thermal observation · unconfirmed</span><span><span className="legend-symbol legend-cluster" />Candidate incident · simulated</span><span><span className="legend-symbol legend-priority" />Risk area</span><span className="map-footer-right"><Database size={12} />Organizer / external feeds disconnected</span></div>
        </section>
        <section className="panel alerts-panel">
          <div className="panel-heading alerts-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><AlertTriangle size={16} /></span><h2>Priority alerts</h2><span className="alert-total">{String(alerts.length).padStart(2, "0")}</span></div><p>Areas suggested for operator review</p></div><select className="alert-filter-select" aria-label="Filter priority alerts" value={alertPriority} onChange={(event) => setAlertPriority(event.target.value as Priority | "All")}><option value="All">All ({alerts.length})</option>{(["Critical", "High", "Medium", "Low"] as Priority[]).map((priority) => <option key={priority} value={priority}>{priority} ({alerts.filter((item) => item.priority === priority).length})</option>)}</select></div>
          <div className="alert-list">{visibleAlerts.length ? visibleAlerts.map((item) => <AlertCard key={item.id} item={item} active={selectedAlert === item.id} onSelect={() => onAlertSelect(item)} onPlan={() => onPlanAlert(item)} onContact={() => onContactAuthorities(item)} />) : <div className="alert-empty-state"><ShieldCheck size={17} /><span>No {alertPriority.toLowerCase()} alerts in this scenario.</span></div>}</div>
          <button className="text-link alert-list-link" onClick={() => onPageChange("priorities")}>Review alert history <ArrowUpRight size={14} /></button>
        </section>
      </div>
      <OverviewCharts />
      <div className="secondary-grid">
        <section className="panel operational-handoff-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Database size={16} /></span><h2>Operational handoff</h2></div><p>Overview summarizes; detailed records stay in their dedicated pages.</p></div></div>
          <div className="handoff-list"><div><span>Incident records</span><b>{clusterData.length} candidate clusters</b><small>Open Incidents for evidence and extent.</small></div><div><span>Observation records</span><b>{detections.length} thermal observations</b><small>Open Fire Intelligence for source and confidence.</small></div><div><span>Authority workflow</span><b>0 public warnings sent</b><small>Authority approval is required before external channels.</small></div></div>
          <div className="handoff-actions"><button className="secondary-button" onClick={() => onPageChange("clusters")}>Open incidents <ArrowUpRight size={14} /></button><button className="secondary-button" onClick={() => onPageChange("detections")}>Fire intelligence <ArrowUpRight size={14} /></button><button className="secondary-button" onClick={() => onPageChange("authority")}>Coordinate authorities <ArrowUpRight size={14} /></button></div>
        </section>
        <section className="panel mission-preview-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Plane size={16} /></span><h2>Reconnaissance</h2></div><p>Operational follow-up · simulated</p></div><button className="text-link" onClick={() => onPageChange("missions")}>View missions <ArrowUpRight size={14} /></button></div>
          <div className="mission-preview-card"><div className="mission-preview-top"><span className="mission-state-dot" /><span className="mission-status">SIMULATED · IN PROGRESS</span><span className="mission-id">DEMO-MSN-014</span></div><h3>Eastern ridge reconnaissance</h3><div className="mission-target"><MapPin size={13} />Tizi Ouzou <span>·</span> CL-028</div><div className="mission-progress"><span style={{ width: "58%" }} /></div><div className="mission-preview-bottom"><span><Plane size={13} />Atlas-Recon-X1</span><span>58% simulated</span></div></div>
          <button className="mission-create-inline" onClick={() => onPageChange("missions")}><Plus size={15} />Open mission workflow</button>
        </section>
      </div>
      <div className="data-footnote"><AlertTriangle size={13} /><span>{live?.status?.data_ready ? "Processed/cleaned data connected (FIRMS/geofences/depots). Values still require operator review; observations are not confirmed fires." : "All values shown are illustrative UI sample data. Satellite observations indicate possible hotspots; they do not confirm a fire."}</span></div>
    </div>
  );
}
