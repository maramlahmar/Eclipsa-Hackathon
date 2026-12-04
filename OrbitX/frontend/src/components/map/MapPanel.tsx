import { useEffect, useMemo, useState } from 'react';
import { Circle, CircleMarker, GeoJSON, MapContainer, Marker, Polyline, Popup, TileLayer, Tooltip, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Crosshair, Maximize2, Minus, Plane, Plus, X } from 'lucide-react';
import type { Coordinate, Detection, IncidentCluster, MapRoute } from '../../types';
import { useI18n } from "../../i18n/I18nContext";
import { priorityColors } from '../../features/incidents/priority';
import { PriorityBadge } from '../incidents/PriorityBadge';
import { candidateDepots } from '../../features/uav/missionData';

type DepotMarker = { id: string; name: string; coord: Coordinate };
type RouteLatLng = { coordinates: Coordinate[]; progress: number; feasible: boolean; phase?: MapRoute['phase'] };

function toneForPriority(priority: string) {
  if (priority === 'Critical') return '#EF4444';
  if (priority === 'High') return '#FF8733';
  if (priority === 'Medium') return '#FF8733';
  return '#8998AA';
}
function iconHtml(kind: 'detection' | 'incident' | 'depot' | 'drone' | 'cluster', color: string, label?: string, heading?: number) {
  if (kind === 'depot') return `<div class="lf-icon lf-depot"><span class="lf-depot-dot"></span><span class="lf-depot-label">${label || 'DEPOT'}</span></div>`;
  if (kind === 'drone') return `<div class="lf-icon lf-drone" style="transform:rotate(${heading || 0}deg)"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#36C5D9" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg></div>`;
  if (kind === 'cluster') return `<div class="lf-icon lf-cluster" style="border-color:${color};color:${color}"><span>${label || ''}</span></div>`;
  if (kind === 'incident') return `<div class="lf-icon lf-incident" style="--c:${color}"><span class="lf-incident-ring"></span><span class="lf-incident-core"></span></div>`;
  return `<div class="lf-icon lf-detection" style="--c:${color}"><span class="lf-detection-core"></span></div>`;
}
function makeIcon(kind: 'detection' | 'incident' | 'depot' | 'drone' | 'cluster', color: string, label?: string, heading?: number) {
  const size = kind === 'drone' ? 28 : kind === 'depot' ? 44 : kind === 'cluster' ? 34 : 22;
  return L.divIcon({ className: 'lf-div-icon', html: iconHtml(kind, color, label, heading), iconSize: [size, size], iconAnchor: [size / 2, size / 2], popupAnchor: [0, -size / 2] });
}

function FocusController({ focus, selected, detections, clusters, depots }: { focus: Coordinate | null; selected: string | null; detections: Detection[]; clusters: IncidentCluster[]; depots: DepotMarker[] }) {
  const map = useMap();
  useEffect(() => { setTimeout(() => map.invalidateSize(), 50); }, [map]);
  useEffect(() => {
    if (selected) {
      const det = detections.find(d => d.id === selected);
      if (det && Number.isFinite(det.coordinate[0]) && Number.isFinite(det.coordinate[1])) { map.flyTo([det.coordinate[0], det.coordinate[1]], Math.max(map.getZoom(), 8), { duration: 0.8 }); return; }
      const cl = clusters.find(c => c.id === selected);
      if (cl) { map.flyTo([cl.coordinate[0], cl.coordinate[1]], Math.max(map.getZoom(), 8), { duration: 0.8 }); return; }
      const dep = depots.find(d => d.id === selected);
      if (dep) { map.flyTo([dep.coord[0], dep.coord[1]], Math.max(map.getZoom(), 8), { duration: 0.8 }); return; }
    }
    if (focus && Number.isFinite(focus[0]) && Number.isFinite(focus[1])) map.flyTo([focus[0], focus[1]], Math.max(map.getZoom(), 7), { duration: 0.8 });
  }, [focus, selected, detections, clusters, depots, map]);
  return null;
}

function ZoomControls({ onReset }: { onReset: () => void }) {
  const map = useMap();
  const { t } = useI18n();
  return <div className="map-tools">
    <button aria-label={t("map.center")} title={t("map.center")} onClick={() => { onReset(); map.setView([28.7, 2.5], 6); }}><Crosshair size={15} /></button>
    <button aria-label={t("map.zoomOut")} title={t("map.zoomOut")} onClick={() => map.zoomOut()}><Minus size={15} /></button>
    <button aria-label={t("map.zoomIn")} title={t("map.zoomIn")} onClick={() => map.zoomIn()}><Plus size={15} /></button>
    <button aria-label="Expand map" title="Expand map" onClick={(event) => { const el = (event.currentTarget as HTMLElement).closest('.map-visual'); if (el && !document.fullscreenElement) void (el as any).requestFullscreen?.(); else if (document.fullscreenElement) void document.exitFullscreen(); setTimeout(() => map.invalidateSize(), 150); }}><Maximize2 size={15} /></button>
  </div>;
}

function isValidCoord(c: unknown): c is Coordinate {
  return Array.isArray(c) && c.length === 2 && Number.isFinite(c[0]) && Number.isFinite(c[1]) && Math.abs(c[0]) <= 90 && Math.abs(c[1]) <= 180;
}

function bearing(from: Coordinate, to: Coordinate) {
  const toRad = (v:number)=>v*Math.PI/180; const toDeg=(v:number)=>v*180/Math.PI;
  const y = Math.sin(toRad(to[1]-from[1])) * Math.cos(toRad(to[0]));
  const x = Math.cos(toRad(from[0]))*Math.sin(toRad(to[0])) - Math.sin(toRad(from[0]))*Math.cos(toRad(to[0]))*Math.cos(toRad(to[1]-from[1]));
  return (toDeg(Math.atan2(y,x))+360)%360;
}

export function MapPanel({ focus, selectedDetection, onDetectionSelect, detections, clusters, onSendDrone, onClearSelection, route, full = false, depots, routePath, spread, geofences }: {
  focus: Coordinate | null;
  selectedDetection: string | null;
  onDetectionSelect: (item: Detection) => void;
  detections: Detection[];
  clusters: IncidentCluster[];
  onSendDrone?: (item: Detection) => void;
  onClearSelection?: () => void;
  route?: MapRoute;
  full?: boolean;
  depots?: DepotMarker[];
  routePath?: RouteLatLng;
  spread?: { coordinate: Coordinate; horizon: number } | null;
  geofences?: any;
}) {
  const { t, tStatus } = useI18n();
  const [showDetections, setShowDetections] = useState(false);
  const [showClusters, setShowClusters] = useState(true);
  const [showPriority, setShowPriority] = useState(true);
  const [showDepots, setShowDepots] = useState(true);
  const [showGeofences, setShowGeofences] = useState(true);
  const [resetKey, setResetKey] = useState(0);
  const depotList = useMemo(() => (depots && depots.length ? depots : candidateDepots).filter(d => isValidCoord(d.coord)), [depots]);
  const selectedItem = selectedDetection ? detections.find((item) => item.id === selectedDetection) : undefined;

  const routeLatLngs = useMemo(() => {
    if (routePath?.coordinates?.length) return routePath.coordinates.filter(isValidCoord);
    if (!route || !route.waypoints?.length) return [] as Coordinate[];
    // fallback: cannot map schematic x/y safely without context; no route drawn
    return [] as Coordinate[];
  }, [routePath, route]);
  const routeProgress = routePath?.progress ?? route?.progress ?? 0;
  const routeFeasible = routePath?.feasible ?? route?.feasible ?? true;
  const routePhase = routePath?.phase ?? route?.phase;

  const drone = useMemo(() => {
    if (!routeLatLngs.length || routeLatLngs.length < 2 || routeProgress <= 0) return null;
    const pts = routeLatLngs;
    const segLens = pts.slice(1).map((p, i) => Math.hypot(p[0]-pts[i][0], p[1]-pts[i][1]));
    const total = segLens.reduce((a,b)=>a+b,0);
    if (total === 0) return { pos: pts[0], heading: 0 };
    let rem = total * Math.max(0, Math.min(1, routeProgress));
    for (let i=0;i<segLens.length;i++) {
      const len = segLens[i]; const a=pts[i], b=pts[i+1];
      if (rem <= len || i===segLens.length-1) { const r=len===0?0:rem/len; const pos:Coordinate=[a[0]+(b[0]-a[0])*r, a[1]+(b[1]-a[1])*r]; return { pos, heading: bearing(a,b) }; }
      rem -= len;
    }
    return { pos: pts[pts.length-1], heading: 0 };
  }, [routeLatLngs, routeProgress]);

  const progressLine = useMemo(() => {
    if (!routeLatLngs.length || routeLatLngs.length < 2) return [] as Coordinate[];
    const pts = routeLatLngs; const segLens = pts.slice(1).map((p,i)=>Math.hypot(p[0]-pts[i][0], p[1]-pts[i][1]));
    const total = segLens.reduce((a,b)=>a+b,0); if (total===0) return [pts[0]];
    let rem = total * Math.max(0, Math.min(1, routeProgress)); const out:Coordinate[]=[pts[0]];
    for (let i=0;i<segLens.length;i++){ const len=segLens[i], a=pts[i], b=pts[i+1]; if (rem>=len && i<segLens.length-1){ out.push(b); rem-=len; continue; } const r=len===0?0:Math.max(0,Math.min(1,rem/len)); out.push([a[0]+(b[0]-a[0])*r,a[1]+(b[1]-a[1])*r]); break; }
    return out;
  }, [routeLatLngs, routeProgress]);

  const clusterGroups = useMemo(() => {
    const by: Record<string, Detection[]> = {};
    detections.forEach(d => { if (!isValidCoord(d.coordinate)) return; const key = d.region; (by[key] ||= []).push(d); });
    return by;
  }, [detections]);

  return (
    <div className={"map-visual " + (full ? "map-visual-full" : "") }>
      <div className="map-art map-leaflet">
        <MapContainer center={[28.7, 2.5]} zoom={6} minZoom={4} maxZoom={14} scrollWheelZoom={true} style={{ height: '100%', width: '100%' }} zoomControl={false}>
          <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <FocusController focus={focus} selected={selectedDetection} detections={detections} clusters={clusters} depots={depotList} />
          <ZoomControls onReset={() => setResetKey(v=>v+1)} />

          {showPriority && clusters.filter(c=>isValidCoord(c.coordinate)).map((cluster) => {
            const color = priorityColors[cluster.priority];
            const area = Number((cluster as any).areaKm2 || 0);
            const radius = area > 0 ? Math.max(4000, Math.sqrt(area/Math.PI)*1000) : (cluster.priority === 'Critical' ? 26000 : cluster.priority === 'High' ? 20000 : 14000);
            return <Circle key={cluster.id + '-zone'} center={[cluster.coordinate[0], cluster.coordinate[1]]} radius={radius} pathOptions={{ color, weight: 1.5, fillColor: color, fillOpacity: 0.10, opacity: 0.75 }}>
              <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("map.risk")} / P1</div><b>{cluster.id}</b><div className="lf-popup-grid"><span>{t("common.priority")}</span><span>{tStatus(cluster.priority)}</span><span>{t("clusters.observations")}</span><span>{cluster.count}</span><span>{t("common.source")}</span><span>FIRMS/P1 ({t("common.derived")})</span></div></div></Popup>
            </Circle>;
          })}

          {showGeofences && geofences && <GeoJSON data={geofences} style={(feature: any) => {
            const p = feature?.properties?.priority || '';
            const color = p === 'CRITICAL' ? '#EF4444' : p === 'HIGH' ? '#FF8733' : '#36C5D9';
            return { color, weight: 1.5, fillColor: color, fillOpacity: 0.10, dashArray: '6 4' };
          }} onEachFeature={(feature: any, layer: any) => {
            const pr = feature?.properties || {};
            layer.bindPopup(`<div class="lf-popup"><div class="lf-popup-eyebrow">{t("map.geofences")}</div><b>${pr.name || pr.zone_id || 'Zone'}</b><div class="lf-popup-grid"><span>ID</span><span>${pr.zone_id || '-'}</span><span>{t("common.category")}</span><span>${pr.category || '-'}</span><span>{t("common.priority")}</span><span>${pr.priority || '-'}</span></div></div>`);
          }} />}

          {showClusters && clusters.filter(c=>isValidCoord(c.coordinate)).map((cluster) => {
            const color = priorityColors[cluster.priority];
            return <CircleMarker key={cluster.id} center={[cluster.coordinate[0], cluster.coordinate[1]]} radius={14} pathOptions={{ color, weight: 1.5, fillColor: color, fillOpacity: 0.10, dashArray: '4 3' }}>
              <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("overview.incident")}</div><b>{cluster.id} — {cluster.region}</b><div className="lf-popup-grid"><span>{t("common.priority")}</span><span>{tStatus(cluster.priority)}</span><span>{t("clusters.observations")}</span><span>{cluster.count}</span><span>{t("clusters.extent")}</span><span>{cluster.extent}</span><span>{t("common.period") || "Period"}</span><span>{cluster.period}</span></div></div></Popup>
            </CircleMarker>;
          })}

          {showDetections && Object.entries(clusterGroups).map(([region, items]) => {
            if (items.length > 1) {
              const lat = items.reduce((s,i)=>s+i.coordinate[0],0)/items.length;
              const lon = items.reduce((s,i)=>s+i.coordinate[1],0)/items.length;
              const top = items.slice().sort((a,b)=> ({Critical:4,High:3,Medium:2,Low:1}[b.priority]||0)-({Critical:4,High:3,Medium:2,Low:1}[a.priority]||0))[0];
              const color = toneForPriority(top.priority);
              return <Marker key={`cluster-${region}`} position={[lat,lon]} icon={makeIcon('cluster', color, String(items.length))} eventHandlers={{ click: () => onDetectionSelect(top) }}>
                <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("map.thermalObs")}</div><b>{region} — {items.length} {t("common.observations")}</b><div className="lf-popup-list">{items.map(it => <button key={it.id} className="lf-popup-link" onClick={() => onDetectionSelect(it)}>{it.id} · {it.priority} · {it.frp.toFixed(1)} MW</button>)}</div></div></Popup>
              </Marker>;
            }
            const item = items[0]; const color = toneForPriority(item.priority);
            return <Marker key={item.id} position={[item.coordinate[0], item.coordinate[1]]} icon={makeIcon('detection', '#36C5D9')} eventHandlers={{ click: () => onDetectionSelect(item) }}>
              <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("map.thermalObs")} · {t("common.satellite")}</div><b>{item.id}</b><div className="lf-popup-grid"><span>{t("map.location")}</span><span>{item.region}</span><span>Lat/Lng</span><span>{item.coordinate[0].toFixed(3)}, {item.coordinate[1].toFixed(3)}</span><span>{t("common.priority")}</span><span style={{color}}>{item.priority}</span><span>{t("common.status")}</span><span>{item.confidence} confidence</span><span>{t("map.acquired")}</span><span>{item.acquired}</span><span>FRP</span><span>{item.frp.toFixed(1)} MW</span></div>{onSendDrone && <button className="lf-popup-action" onClick={() => onSendDrone(item)}>{t("common.openMission")}</button>}</div></Popup>
              <Tooltip direction="top" offset={[0,-8]} opacity={0.95}><span className="lf-tooltip">{item.region} · {item.id}</span></Tooltip>
            </Marker>;
          })}

          {showDepots && depotList.map((depot) => (
            <Marker key={depot.id} position={[depot.coord[0], depot.coord[1]]} icon={makeIcon('depot', '#36C5D9', depot.name)}>
              <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("map.depotsLabel")}</div><b>{depot.name}</b><div className="lf-popup-grid"><span>ID</span><span>{depot.id}</span><span>Lat/Lng</span><span>{depot.coord[0].toFixed(4)}, {depot.coord[1].toFixed(4)}</span><span>{t("common.status")}</span><span>{t("common.unverifiedCandidate") || "Unverified candidate"}</span></div></div></Popup>
            </Marker>
          ))}

          {routeLatLngs.length > 1 && <>
            <Polyline positions={routeLatLngs.map(c=>[c[0],c[1]] as [number,number])} pathOptions={{ color: routeFeasible ? '#FF8733' : '#EF4444', weight: 2, opacity: 0.45, dashArray: '8 8' }} />
            {progressLine.length > 1 && <Polyline positions={progressLine.map(c=>[c[0],c[1]] as [number,number])} pathOptions={{ color: routeFeasible ? '#36C5D9' : '#EF4444', weight: 3, opacity: 0.95 }} />}
            <CircleMarker center={[routeLatLngs[0][0], routeLatLngs[0][1]]} radius={5} pathOptions={{color:'#36C5D9',fillColor:'#36C5D9',fillOpacity:1,weight:2}}><Popup><div className="lf-popup"><b>{t("common.depotReturn") || "Depot"}</b></div></Popup></CircleMarker>
            {routeLatLngs.slice(1,-1).map((p,i)=>(<CircleMarker key={i} center={[p[0],p[1]]} radius={5} pathOptions={{color:i===0?'#FF8733':'#E8EEF5',fillColor:i===0?'#FF8733':'#E8EEF5',fillOpacity:0.9,weight:2}}><Popup><div className="lf-popup"><b>{i===0?'Incident target':'Inspection waypoint'}</b></div></Popup></CircleMarker>))}
          </>}
          {drone && routeFeasible && <Marker position={[drone.pos[0], drone.pos[1]]} icon={makeIcon('drone', '#36C5D9', undefined, drone.heading)}><Popup><div className="lf-popup"><div className="lf-popup-eyebrow">UAV</div><b>Atlas-Recon-X1</b><div className="lf-popup-grid"><span>{t("common.phase") || "Phase"}</span><span>{routePhase || 'In flight'}</span><span>{t("common.progress") || "Progress"}</span><span>{Math.round(routeProgress*100)}%</span></div><small className="lf-note">{t("common.simulatedPosition") || "Simulated position only."}</small></div></Popup></Marker>}

          {spread && isValidCoord(spread.coordinate) && <Circle center={[spread.coordinate[0], spread.coordinate[1]]} radius={(spread.horizon || 3) * 1800} pathOptions={{ color:'#FF8733', weight:1.5, fillColor:'#FF8733', fillOpacity:0.08, dashArray:'6 4' }} />}
        </MapContainer>
      </div>

      <div className="map-overlay-grid" />
      {!full && selectedItem && onSendDrone && <aside className="map-selection-card"><div className="map-selection-top"><div><small>{t("map.selectedIncident")}</small><b>{selectedItem.region}</b></div>{onClearSelection && <button className="map-selection-close" onClick={onClearSelection} aria-label={t("map.closeSelection")}><X size={14} /></button>}</div><div className="map-selection-meta"><PriorityBadge level={selectedItem.priority} /><span>{selectedItem.frp.toFixed(1)} MW · {selectedItem.confidence}</span></div><button className="primary-button" onClick={() => onSendDrone(selectedItem)}><Plane size={15} />{t("common.openMission")}</button><small className="map-selection-note">{t("map.simStartsAfterP4")}</small></aside>}

      <div className="map-layer-switcher" aria-label={t("map.layers")}>
        <button className={showDetections ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowDetections(!showDetections)} aria-pressed={showDetections}><span className="layer-dot layer-orange" />{t("map.thermal")} (FIRMS)</button>
        <button className={showClusters ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowClusters(!showClusters)} aria-pressed={showClusters}><span className="layer-dot layer-gold" />{t("map.candidates")} (P1)</button>
        <button className={showPriority ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowPriority(!showPriority)} aria-pressed={showPriority}><span className="layer-dot layer-red" />{t("map.risk")} (P1)</button>
        <button className={showDepots ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowDepots(!showDepots)} aria-pressed={showDepots}><span className="layer-dot layer-cyan" />{t("map.depots")}</button>
        <button className={showGeofences ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowGeofences(!showGeofences)} aria-pressed={showGeofences}><span className="layer-dot layer-red" />{t("map.geofences")}</button>
      </div>
      <div className="map-scale">{t("map.algeria")} <span /> OSM</div>
      <div className="map-caption"><span className="map-caption-pulse" />OpenStreetMap / FIRMS / P1-P2 {spread ? '· P2 spread' : ''}</div>
    </div>
  );
}
