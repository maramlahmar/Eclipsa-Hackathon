import { useEffect, useState } from "react";
import { Crosshair, Layers2, Map, MapPin, MoreHorizontal, Navigation, Plane } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { DetectionDetail } from "../../components/incidents/DetectionDetail";
import { MapPanel } from "../../components/map/MapPanel";
import { api } from "../../services/api";
import type { Coordinate, Detection, Priority } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function toPriority(conf?: string | null, frp?: number | null): Priority {
  const c = (conf || "").toLowerCase();
  if (c.includes("high") || (frp ?? 0) >= 30) return "High";
  if (c.includes("nominal") || c.includes("medium") || (frp ?? 0) >= 10) return "Medium";
  if (c.includes("low")) return "Low";
  return "Medium";
}

export function LiveMapPage({ focus, selectedDetection, onDetectionSelect, onSendDrone }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void; onSendDrone: (item: Detection) => void }) {
  const { t } = useI18n();
  const [region, setRegion] = useState("Northern Algeria");
  const [rows, setRows] = useState<Detection[]>([]);
  const [depots, setDepots] = useState<{id:string;name:string;coord:Coordinate}[]>([]);
  const [geofences, setGeofences] = useState<any>(null);
  const [source, setSource] = useState("demo");
  const [p1Items, setP1Items] = useState<any[]>([]);

  useEffect(() => {
    api.firms(300).then((res) => {
      const items = (res?.items || []).map((d: any, i: number) => ({
        id: d.id || `FIRMS-${i + 1}`,
        region: d.admin_area || d.source || "Algeria",
        coordinate: [Number(d.latitude), Number(d.longitude)] as [number, number],
        satellite: d.source || "FIRMS",
        frp: Number(d.frp_mw ?? 0),
        confidence: d.confidence_label || "Unknown",
        brightness: Number(d.brightness ?? d.bright_ti4 ?? 0),
        acquired: d.acq_datetime_utc || "-",
        priority: toPriority(d.confidence_label, d.frp_mw),
      }));
      if (items.length) { setRows(items); setSource("processed"); }
    }).catch(() => {});
    api.depots().then((res) => {
      const items = (res?.depots || []).map((d: any) => ({ id: d.depot_id, name: d.name, coord: [Number(d.latitude), Number(d.longitude)] as [number, number] }));
      if (items.length) setDepots(items);
    }).catch(() => {});
    api.geofences().then((res) => { if (res?.type === "FeatureCollection") setGeofences(res); }).catch(() => {});
    api.p1Incidents?.(50).then((r:any)=>{ if(r?.items) setP1Items(r.items); }).catch(()=>{});
  }, []);

  const activeDetection = selectedDetection ? rows.find((item) => item.id === selectedDetection) || null : null;
  return (
    <div className="page-content subpage-content">
      <PageHeading eyebrow="COMMAND — GEOSPATIAL VIEW" title="National map" description="" />
      <div className="filter-bar"><select value={region} onChange={(e) => setRegion(e.target.value)}><option value="Northern Algeria">{t("map.northernAlgeria")}</option><option value="All Algeria">{t("map.allAlgeria")}</option><option value="Tell Atlas">{t("map.tellAtlas")}</option></select></div>
      <div className="full-map-layout"><section className="panel map-panel full-map-card"><div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Map size={16} /></span><h2>{region}</h2><span className="sample-tag">{rows.length} {t("map.displayed")}</span></div><p>{t("map.clickInspect")}</p></div><button className="icon-button subtle-button" aria-label="More map options"><MoreHorizontal size={18} /></button></div><MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={rows} clusters={(p1Items as any[])} onSendDrone={onSendDrone} depots={depots} geofences={geofences} full /><div className="map-footer"><span><span className="legend-symbol legend-detection" />{t("map.thermalObs")}</span><span><span className="legend-symbol legend-cluster" />{t("map.clusterExtent")}</span><span><span className="legend-symbol legend-priority" />{t("map.priorityArea")}</span><span className="map-footer-right"><Navigation size={12} />{t("map.osmProcessed")}</span></div></section>
        <aside className="panel map-details-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Crosshair size={16} /></span><h2>{t("map.selectedObservation")}</h2></div><p>{selectedDetection || t("map.choosePoint")}</p></div></div>{activeDetection ? <><DetectionDetail item={activeDetection} /><button className="primary-button map-detail-send" onClick={() => onSendDrone(activeDetection)}><Plane size={15} />{t("common.openMission")}</button><small className="map-selection-note">Simulation only — P04 safety checks run first.</small></> : <div className="empty-detail"><span className="empty-detail-icon"><MapPin size={20} /></span><b>{t("map.choosePoint")}</b><p>{t("map.detailsHere")}</p></div>}<div className="map-detail-separator" /><div className="layer-summary"><div className="section-eyebrow">{t("map.visibleLayers")}</div><div><span className="layer-dot layer-orange" />{t("map.satObs")} <b>{rows.length}</b></div><div><span className="layer-dot layer-cyan" />{t("map.relatedClusters")} <b>{(p1Items as any[]).length}</b></div><div><span className="layer-dot layer-red" />{t("map.depotsLabel")} <b>{depots.length}</b></div></div></aside></div>
    </div>
  );
}
