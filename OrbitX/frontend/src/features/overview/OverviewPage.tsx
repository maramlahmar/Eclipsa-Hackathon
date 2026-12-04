import { useEffect, useState } from "react";
import { Activity, AlertTriangle, ArrowUpRight, Database, Flame, MapPinned, Plane, Satellite, ShieldCheck } from "lucide-react";
import { AlertCard } from "../../components/alerts/AlertCard";
import { MapPanel } from "../../components/map/MapPanel";
import { MetricCard } from "../../components/dashboard/MetricCard";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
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
  const [alertPriority, setAlertPriority] = useState<Priority | "All">("All");
  const [live, setLive] = useState<any>(null);
  const [mapDetections, setMapDetections] = useState<Detection[]>([]);
  const [mapGeofences, setMapGeofences] = useState<any>(null);
  const [chainStatus, setChainStatus] = useState<any>(null);
  const [chainBusy, setChainBusy] = useState(false);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [p1Items, setP1Items] = useState<any[]>([]);

  useEffect(() => {
    Promise.all([
      api.dataStatus().catch(() => null),
      api.firms(200).catch(() => null),
      api.geofences().catch(() => null),
      api.depots().catch(() => null),
      api.p1Incidents?.(50).catch(() => null),
    ]).then(([status, firms, geofences, depots, p1]) => {
      setLive({ status, firms, geofences, depots, p1 });
      if (geofences?.type === "FeatureCollection") setMapGeofences(geofences);
      if (p1?.items) setP1Items(p1.items);
    });
    loadDetections(200).then(setMapDetections).catch(() => {});
    api.p3Alerts().then((r: any) => setAlerts(r?.items || [])).catch(() => {});
  }, []);

  async function runChain() {
    setChainBusy(true);
    try {
      const p1 = await api.p1Run(1000);
      const p2 = await api.p2ForecastFromP1(5);
      const p3 = await api.p3EvaluateFromP1(10);
      setChainStatus({ p1: p1?.incident_count ?? p1?.count ?? 0, p2: p2?.count ?? 0, p3: p3?.alerts_created ?? 0, p3Total: p3?.total_alerts_stored ?? 0 });
      const p1latest = await api.p1Incidents?.(50).catch(() => null);
      if (p1latest?.items) setP1Items(p1latest.items);
    } catch (e: any) {
      setChainStatus({ error: e?.message || "Chain failed" });
    } finally {
      setChainBusy(false);
    }
  }
  useEffect(() => { runChain().catch(() => {}); }, []);

  const criticalCount = p1Items.filter((it: any) => String(it?.priority?.priority_category || "").toUpperCase().includes("CRIT")).length;
  const highCount = p1Items.filter((it: any) => String(it?.priority?.priority_category || "").toUpperCase().includes("HIGH")).length;
  const activeMissionCount = missions.filter((item) => item.status === "In progress" || (item.status as string) === "Ready for Approval").length;
  const visibleAlerts = (alerts as any[]).slice(0, 3);

  return (
    <div className="overview-content">
      <PageHeading eyebrow="Unified EOC - Algeria" title="National operations overview" description="" right={<span className="sample-tag sample-tag-large">{live?.status?.data_ready ? "ONLINE" : "CONNECTING"}</span>} />
      <div className="metric-grid">
        <MetricCard title="Active incidents" value={String(p1Items.length || chainStatus?.p1 || 0).padStart(2, "0")} note="" icon={Flame} />
        <MetricCard title="Thermal observations" value={String(mapDetections.length || live?.firms?.count || 0).padStart(2, "0")} note="" icon={Satellite} />
        <MetricCard title="Areas at risk" value={String(criticalCount + highCount).padStart(2, "0")} note={`${criticalCount} critical / ${highCount} high`} icon={AlertTriangle} />
        <MetricCard title="Active UAV missions" value={String(activeMissionCount).padStart(2, "0")} note="" icon={Plane} />
      </div>
      <div className="primary-grid">
        <section className="panel map-panel">
          <div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>National situation map</h2></div></div><button className="panel-action" onClick={() => onPageChange("map")}>Open map <ArrowUpRight size={14} /></button></div>
          <MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={mapDetections} clusters={p1Items.map((it: any, idx: number) => ({ id: it.incident_id || `INC-${idx}`, region: `Incident ${idx + 1}`, zone: "", priority: (it.priority?.priority_category || "Medium") as any, confidence: (it.priority?.confidence_label || "") as any, detections: it.observation_count || 0, count: it.observation_count || 0, extent: `${Number(it.metrics?.area_km2||0).toFixed(2)} km2`, period: `${(it.start_time_utc || "").slice(11, 16)}-${(it.end_time_utc || "").slice(11, 16)}`, avgFrp: Number(it.positive_frp_median_mw || 0), frp: Number(it.positive_frp_median_mw || 0), density: "" , color: "#f97316", status: "Active", window: `${(it.start_time_utc || "").slice(11, 16)}-${(it.end_time_utc || "").slice(11, 16)}`, areaKm2: it.metrics?.area_km2 || 0, center: [Number(it.latitude), Number(it.longitude)] as [number, number], coordinate: [Number(it.latitude), Number(it.longitude)] as [number, number] }))} onSendDrone={onSendDrone} onClearSelection={onClearSelection} geofences={mapGeofences} depots={(live?.depots?.items || []).map((d:any)=>({id:d.depot_id||d.id,name:d.name||d.depot_id,coord:[Number(d.latitude),Number(d.longitude)] as [number,number]}))} />
          <div className="map-footer"><span><span className="legend-symbol legend-detection" />Thermal observation</span><span><span className="legend-symbol legend-cluster" />Incident</span></div>
        </section>
        <section className="panel alerts-panel">
          <div className="panel-heading alerts-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><AlertTriangle size={16} /></span><h2>Priority alerts</h2><span className="alert-total">{String(alerts.length).padStart(2, "0")}</span></div></div><button className="panel-action" onClick={() => onPageChange("priorities")}>Open alerts <ArrowUpRight size={14} /></button></div>
          <div className="alert-list">{visibleAlerts.length ? visibleAlerts.map((item: any) => <AlertCard key={item.id} item={item} active={selectedAlert === item.id} onSelect={() => onAlertSelect(item)} onPlan={() => onPlanAlert(item)} onContact={() => onContactAuthorities(item)} />) : <div className="alert-empty">No alerts.</div>}</div>
        </section>
      </div>
      <OverviewCharts />
      <div className="secondary-grid">
        <section className="panel handoff-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Database size={16} /></span><h2>Operational handoff</h2></div></div></div>
          <div className="handoff-list"><button onClick={() => onPageChange("detections")}><div><span>Fire intelligence</span></div><ArrowUpRight size={14} /></button><button onClick={() => onPageChange("clusters")}><div><span>Incidents</span></div><ArrowUpRight size={14} /></button><button onClick={() => onPageChange("priorities")}><div><span>Alert center</span></div><ArrowUpRight size={14} /></button><button onClick={() => onPageChange("spread")}><div><span>Fire spread</span></div><ArrowUpRight size={14} /></button></div>
        </section>
        <section className="panel mission-preview">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Plane size={16} /></span><h2>Reconnaissance</h2></div></div><button className="panel-action" onClick={() => onPageChange("missions")}>Open <ArrowUpRight size={14} /></button></div>
          <div className="mission-preview-card">
            <div className="mission-preview-top"><span className="mission-state-dot" /><span className="mission-status">ACTIVE</span></div>
            <h3>{p1Items[0]?.incident_id ? `Incident ${String(p1Items[0].incident_id).slice(-10)}` : "No incident"}</h3>
            <div className="mission-preview-meta">{p1Items[0]?.latitude != null ? `${Number(p1Items[0].latitude).toFixed(3)}, ${Number(p1Items[0].longitude).toFixed(3)}` : "—"}</div>
            <div className="mission-preview-bottom"><span>{p1Items.length} incidents</span><button className="mission-open-link" onClick={() => onPageChange("missions")}>Open</button></div>
          </div>
        </section>
      </div>
    </div>
  );
}
