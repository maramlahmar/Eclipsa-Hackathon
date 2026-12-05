import { useEffect, useState } from "react";
import { Activity, AlertTriangle, ArrowUpRight, Database, Flame, MapPinned, Plane, Satellite, ShieldCheck } from "lucide-react";
import { AlertCard } from "../../components/alerts/AlertCard";
import { MapPanel } from "../../components/map/MapPanel";
import { toIncidentZones, toSpreadForecasts } from "../../components/map/incidentZones";
import { MetricCard } from "../../components/dashboard/MetricCard";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import { loadDetections, loadAlerts } from "../../services/data";
import { OverviewCharts } from "./OverviewCharts";
import type { AlertItem, AppPage, Detection, Mission, Priority } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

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
  const { t } = useI18n();
  const [alertPriority, setAlertPriority] = useState<Priority | "All">("All");
  const [live, setLive] = useState<any>(null);
  const [mapDetections, setMapDetections] = useState<Detection[]>([]);
  const [mapGeofences, setMapGeofences] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [p1Items, setP1Items] = useState<any[]>([]);
  const [spreads, setSpreads] = useState<any[]>([]);

  useEffect(() => {
    // Read-only: consume persisted P01 incidents and P2 forecasts. No re-clustering
    // is triggered from the dashboard, so map zones always match the run artifacts.
    Promise.all([
      api.dataStatus().catch(() => null),
      api.firms(200).catch(() => null),
      api.geofences().catch(() => null),
      api.depots().catch(() => null),
      api.p1Incidents?.(50).catch(() => null),
      api.p2LatestForecasts?.().catch(() => null),
    ]).then(([status, firms, geofences, depots, p1, p2]) => {
      setLive({ status, firms, geofences, depots, p1 });
      if (geofences?.type === "FeatureCollection") setMapGeofences(geofences);
      if (p1?.items) setP1Items(p1.items);
      if (p2?.items) setSpreads(toSpreadForecasts(p2.items));
    });
    loadDetections(200).then(setMapDetections).catch(() => {});
    api.p3Alerts().then((r: any) => setAlerts(r?.items || [])).catch(() => {});
    loadAlerts().then((fresh) => { if (fresh.length) setAlerts(fresh); }).catch(() => {});
  }, []);

  const criticalCount = p1Items.filter((it: any) => String(it?.priority?.priority_category || "").toUpperCase().includes("CRIT")).length;
  const highCount = p1Items.filter((it: any) => String(it?.priority?.priority_category || "").toUpperCase().includes("HIGH")).length;
  const activeMissionCount = missions.filter((item) => item.status === "In progress" || (item.status as string) === "Ready for Approval").length;
  const visibleAlerts = (alerts as any[]).slice(0, 3);

  return (
    <div className="overview-content">
      <PageHeading eyebrow={t("page.overview.eyebrow")} title={t("page.overview.title")} description="" />
      <div className="metric-grid">
        <MetricCard title={t("overview.activeIncidents")} value={String(p1Items.length || 0).padStart(2, "0")} note="" icon={Flame} />
        <MetricCard title={t("overview.thermalObservations")} value={String(mapDetections.length || live?.firms?.count || 0).padStart(2, "0")} note="" icon={Satellite} />
        <MetricCard title={t("overview.areasAtRisk")} value={String(criticalCount + highCount).padStart(2, "0")} note={`${criticalCount} ${t("overview.critical")} / ${highCount} ${t("overview.high")}`} icon={AlertTriangle} />
        <MetricCard title={t("overview.activeUavMissions")} value={String(activeMissionCount).padStart(2, "0")} note="" icon={Plane} />
      </div>
      <div className="primary-grid">
        <section className="panel map-panel">
          <div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>{t("overview.nationalMap")}</h2></div></div><button className="panel-action" onClick={() => onPageChange("map")}>{t("common.openMap")} <ArrowUpRight size={14} /></button></div>
          <MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={mapDetections} zones={toIncidentZones(p1Items)} spreads={spreads} onSendDrone={onSendDrone} onClearSelection={onClearSelection} geofences={mapGeofences} depots={(live?.depots?.items || []).map((d:any)=>({id:d.depot_id||d.id,name:d.name||d.depot_id,coord:[Number(d.latitude),Number(d.longitude)] as [number,number]}))} />
          <div className="map-footer"><span><span className="legend-symbol legend-priority" />{t("map.zonesP01")}</span><span><span className="legend-symbol legend-detection" />{t("evidence.satellite")}</span><span><span className="legend-symbol legend-p2" />{t("evidence.prediction")}</span></div>
        </section>
        <section className="panel alerts-panel">
          <div className="panel-heading alerts-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><AlertTriangle size={16} /></span><h2>{t("overview.priorityAlerts")}</h2><span className="alert-total">{String(alerts.length).padStart(2, "0")}</span></div></div><button className="panel-action" onClick={() => onPageChange("priorities")}>{t("overview.openAlerts")} <ArrowUpRight size={14} /></button></div>
          <div className="alert-list">{visibleAlerts.length ? visibleAlerts.map((item: any, idx: number) => <AlertCard key={item.id || item.alert_id || `alert-${idx}`} item={item} active={selectedAlert === item.id} onSelect={() => onAlertSelect(item)} onPlan={() => onPlanAlert(item)} onContact={() => onContactAuthorities(item)} />) : <div className="alert-empty">{t("overview.noAlerts")}.</div>}</div>
        </section>
      </div>
      <OverviewCharts detections={mapDetections} />
      <div className="secondary-grid">
        
        <section className="panel mission-preview">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Plane size={16} /></span><h2>{t("overview.reconnaissance")}</h2></div></div><button className="panel-action" onClick={() => onPageChange("missions")}>{t("common.open")} <ArrowUpRight size={14} /></button></div>
          <div className="mission-preview-card">
            <div className="mission-preview-top"><span className="mission-state-dot" /><span className="mission-status">{t("overview.active")}</span></div>
            <h3>{p1Items[0]?.incident_id ? `${t("overview.incident")} ${String(p1Items[0].incident_id).slice(-10)}` : t("overview.noIncident")}</h3>
            <div className="mission-preview-meta">{p1Items[0]?.latitude != null ? `${Number(p1Items[0].latitude).toFixed(3)}, ${Number(p1Items[0].longitude).toFixed(3)}` : "—"}</div>
            <div className="mission-preview-bottom"><span>{p1Items.length} {t("overview.incidents")}</span><button className="mission-open-link" onClick={() => onPageChange("missions")}>{t("common.open")}</button></div>
          </div>
        </section>
      </div>
    </div>
  );
}
