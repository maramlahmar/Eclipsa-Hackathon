import { useEffect, useState } from "react";
import { ChevronDown, Clock3, Crosshair, Layers2, Map, MapPin, MoreHorizontal, Navigation, Plane, Search, SlidersHorizontal } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { DetectionDetail } from "../../components/incidents/DetectionDetail";
import { MapPanel } from "../../components/map/MapPanel";
import { fallbackDetections } from "../../services/data";
import { api } from "../../services/api";
import type { Coordinate, Detection, Priority } from "../../types";

function toPriority(conf?: string | null, frp?: number | null): Priority {
  const c = (conf || "").toLowerCase();
  if (c.includes("high") || (frp ?? 0) >= 30) return "High";
  if (c.includes("nominal") || c.includes("medium") || (frp ?? 0) >= 10) return "Medium";
  if (c.includes("low")) return "Low";
  return "Medium";
}

export function LiveMapPage({ focus, selectedDetection, onDetectionSelect, onSendDrone }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void; onSendDrone: (item: Detection) => void }) {
  const [region, setRegion] = useState("Northern Algeria");
  const [rows, setRows] = useState<Detection[]>(fallbackDetections);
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
      <PageHeading eyebrow="COMMAND — GEOSPATIAL VIEW" title="National map" description="" right={<span className="sample-tag sample-tag-large">{source === "processed" ? "MAP" : "..."}</span>} />
      <div className="filter-bar"><label className="search-control"><Search size={15} /><input placeholder="Search region or observation ID" /></label><select value={region} onChange={(e) => setRegion(e.target.value)}><option>Northern Algeria</option><option>All Algeria</option><option>Tell Atlas</option></select><button className="filter-pill"><Clock3 size={14} />Sample period <ChevronDown size={13} /></button><button className="filter-pill"><SlidersHorizontal size={14} />Confidence <ChevronDown size={13} /></button><button className="export-button"><Layers2 size={14} />Layers</button></div>
      <div className="full-map-layout"><section className="panel map-panel full-map-card"><div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Map size={16} /></span><h2>{region}</h2><span className="sample-tag">{rows.length} DISPLAYED</span></div><p>Click an observation to inspect it or start a mission simulation</p></div><button className="icon-button subtle-button" aria-label="More map options"><MoreHorizontal size={18} /></button></div><MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={rows} clusters={(p1Items as any[])} onSendDrone={onSendDrone} depots={depots} geofences={geofences} full /><div className="map-footer"><span><span className="legend-symbol legend-detection" />Observation</span><span><span className="legend-symbol legend-cluster" />Cluster extent</span><span><span className="legend-symbol legend-priority" />Priority area</span><span className="map-footer-right"><Navigation size={12} />OpenStreetMap / processed data</span></div></section>
        <aside className="panel map-details-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Crosshair size={16} /></span><h2>Selected observation</h2></div><p>{selectedDetection || "Select a map marker"}</p></div></div>{activeDetection ? <><DetectionDetail item={activeDetection} /><button className="primary-button map-detail-send" onClick={() => onSendDrone(activeDetection)}><Plane size={15} />Send demo drone</button><small className="map-selection-note">Simulation only — P04 safety checks run first.</small></> : <div className="empty-detail"><span className="empty-detail-icon"><MapPin size={20} /></span><b>Choose a point on the map</b><p>Observation details will appear here while the map stays in view.</p></div>}<div className="map-detail-separator" /><div className="layer-summary"><div className="section-eyebrow">VISIBLE LAYERS</div><div><span className="layer-dot layer-orange" />Satellite observations <b>{rows.length}</b></div><div><span className="layer-dot layer-cyan" />Related clusters <b>{(p1Items as any[]).length}</b></div><div><span className="layer-dot layer-red" />Depots <b>{depots.length || 2}</b></div></div></aside></div>
    </div>
  );
}
