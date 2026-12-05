import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { Circle, CircleMarker, GeoJSON, MapContainer, Marker, Polygon, Polyline, Popup, Rectangle, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Crosshair, Maximize2, Minus, Plane, Plus, X } from 'lucide-react';
import type { Coordinate, Detection, IncidentZone, MapRoute, MissionRoute, P1IncidentObservation, P2SpreadForecast, UavMissionEvidence } from '../../types';
import { useI18n } from "../../i18n/I18nContext";
import { priorityColors } from '../../features/incidents/priority';
import { PriorityBadge } from '../incidents/PriorityBadge';
import { candidateDepots } from '../../features/uav/missionData';
import { api } from '../../services/api';
import { isValidCoordinate } from './incidentZones';
import { EvidenceBadge, PredictionEvidencePanel, SatelliteEvidencePanel, UavEvidencePanel } from './evidence';

type DepotMarker = { id: string; name: string; coord: Coordinate };
type RouteLatLng = { coordinates: Coordinate[]; progress: number; feasible: boolean; phase?: MapRoute['phase'] };

function zoneLabel(id: string) {
  return String(id || '').replace(/^P01-TEMP-/, '').replace(/[^A-Za-z0-9._-]/g, '');
}

function formatUtc(value?: string | null) {
  const text = String(value || '');
  if (!text) return '—';
  return text.replace('T', ' ').replace('Z', '').slice(0, 16) + 'Z';
}

function confidenceText(value: string | null | undefined, tStatus: (v: string | null | undefined) => string, fallback: string) {
  const raw = String(value || '').toLowerCase();
  if (raw.includes('high')) return tStatus('High');
  if (raw.includes('nominal') || raw.includes('medium')) return tStatus('Medium');
  if (raw.includes('low')) return tStatus('Low');
  return fallback;
}

function iconHtml(kind: 'detection' | 'depot' | 'drone' | 'zone', color: string, label?: string, heading?: number, count?: number) {
  if (kind === 'depot') return `<div class="lf-icon lf-depot"><span class="lf-depot-dot"></span><span class="lf-depot-label">${label || ''}</span></div>`;
  if (kind === 'drone') return `<div class="lf-icon lf-drone-wrap"><div class="lf-drone" style="transform:rotate(${heading || 0}deg)"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#36C5D9" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg></div><span class="lf-drone-sim">SIM</span></div>`;
  if (kind === 'zone') {
    return `<div class="lf-icon lf-zone" style="--c:${color}">
      <span class="lf-zone-halo"></span>
      <span class="lf-zone-core"></span>
      ${label ? `<span class="lf-zone-label">${label}</span>` : ''}
      ${count != null ? `<span class="lf-zone-count">${count}</span>` : ''}
    </div>`;
  }
  return `<div class="lf-icon lf-detection" style="--c:${color}"><span class="lf-detection-core"></span></div>`;
}

function makeIcon(kind: 'detection' | 'depot' | 'drone' | 'zone', color: string, label?: string, heading?: number, count?: number) {
  const size = kind === 'drone' ? 28 : kind === 'depot' ? 44 : kind === 'zone' ? (count != null ? 42 : label ? 32 : 22) : 22;
  return L.divIcon({ className: 'lf-div-icon', html: iconHtml(kind, color, label, heading, count), iconSize: [size, size], iconAnchor: [size / 2, size / 2], popupAnchor: [0, -size / 2] });
}

function FocusController({ focus, selected, detections, zones, depots }: { focus: Coordinate | null; selected: string | null; detections: Detection[]; zones: IncidentZone[]; depots: DepotMarker[] }) {
  const map = useMap();
  useEffect(() => { setTimeout(() => map.invalidateSize(), 50); }, [map]);
  useEffect(() => {
    if (selected) {
      const det = detections.find(d => d.id === selected);
      if (det && isValidCoordinate(det.coordinate)) { map.flyTo([det.coordinate[0], det.coordinate[1]], Math.max(map.getZoom(), 9), { duration: 0.8 }); return; }
      const zone = zones.find(z => z.id === selected);
      if (zone && isValidCoordinate(zone.coordinate)) { map.flyTo([zone.coordinate[0], zone.coordinate[1]], Math.max(map.getZoom(), 8), { duration: 0.8 }); return; }
      const dep = depots.find(d => d.id === selected);
      if (dep) { map.flyTo([dep.coord[0], dep.coord[1]], Math.max(map.getZoom(), 8), { duration: 0.8 }); return; }
    }
    if (focus && isValidCoordinate(focus)) map.flyTo([focus[0], focus[1]], Math.max(map.getZoom(), 7), { duration: 0.8 });
  }, [focus, selected, detections, zones, depots, map]);
  return null;
}

function FitZones({ zones, enabled }: { zones: IncidentZone[]; enabled: boolean }) {
  const map = useMap();
  const fittedKey = useRef('');
  useEffect(() => {
    if (!enabled) return;
    const points: [number, number][] = [];
    for (const zone of zones) {
      if (zone.bbox) {
        points.push([zone.bbox.min_latitude, zone.bbox.min_longitude], [zone.bbox.max_latitude, zone.bbox.max_longitude]);
      } else if (isValidCoordinate(zone.coordinate)) {
        points.push([zone.coordinate[0], zone.coordinate[1]]);
      }
    }
    if (!points.length) return;
    const key = zones.map((zone) => zone.id).join(',');
    if (!key || fittedKey.current === key) return;
    const bounds = L.latLngBounds(points);
    if (!bounds.isValid()) return;
    fittedKey.current = key;
    map.fitBounds(bounds, { padding: [38, 38], maxZoom: 6 });
  }, [zones, enabled, map]);
  return null;
}

function ZoomWatcher({ onZoom }: { onZoom: (zoom: number) => void }) {
  const map = useMapEvents({ zoomend: () => onZoom(map.getZoom()) });
  useEffect(() => { onZoom(map.getZoom()); }, [map, onZoom]);
  return null;
}

function ZoomControls({ zones }: { zones: IncidentZone[] }) {
  const map = useMap();
  const { t } = useI18n();
  const recenter = () => {
    const points: [number, number][] = zones.flatMap((zone) => {
      if (zone.bbox) return [[zone.bbox.min_latitude, zone.bbox.min_longitude], [zone.bbox.max_latitude, zone.bbox.max_longitude]] as [number, number][];
      return isValidCoordinate(zone.coordinate) ? [[zone.coordinate[0], zone.coordinate[1]]] : [];
    });
    if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [38, 38], maxZoom: 6 });
    else map.setView([28.7, 2.5], 5);
  };
  return <div className="map-tools">
    <button aria-label={t("map.center")} title={t("map.center")} onClick={recenter}><Crosshair size={15} /></button>
    <button aria-label={t("map.zoomOut")} title={t("map.zoomOut")} onClick={() => map.zoomOut()}><Minus size={15} /></button>
    <button aria-label={t("map.zoomIn")} title={t("map.zoomIn")} onClick={() => map.zoomIn()}><Plus size={15} /></button>
    <button aria-label={t("map.expand")} title={t("map.expand")} onClick={(event) => { const el = (event.currentTarget as HTMLElement).closest('.map-visual'); if (el && !document.fullscreenElement) void (el as any).requestFullscreen?.(); else if (document.fullscreenElement) void document.exitFullscreen(); setTimeout(() => map.invalidateSize(), 150); }}><Maximize2 size={15} /></button>
  </div>;
}

function bearing(from: Coordinate, to: Coordinate) {
  const toRad = (v:number)=>v*Math.PI/180; const toDeg=(v:number)=>v*180/Math.PI;
  const y = Math.sin(toRad(to[1]-from[1])) * Math.cos(toRad(to[0]));
  const x = Math.cos(toRad(from[0]))*Math.sin(toRad(to[0])) - Math.sin(toRad(from[0]))*Math.cos(toRad(to[0]))*Math.cos(toRad(to[1]-from[1]));
  return (toDeg(Math.atan2(y,x))+360)%360;
}

function ZoneObservationList({ incidentId, expectedCount }: { incidentId: string; expectedCount: number }) {
  const { t, tStatus } = useI18n();
  const [items, setItems] = useState<P1IncidentObservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [visibleCount, setVisibleCount] = useState(30);

  useEffect(() => {
    let live = true;
    setLoading(true); setFailed(false); setItems([]); setVisibleCount(30);
    api.p1IncidentObservations?.(incidentId)
      .then((res: any) => { if (live) setItems(Array.isArray(res?.items) ? res.items : []); })
      .catch(() => { if (live) setFailed(true); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [incidentId]);

  const shown = items.slice(0, visibleCount);
  const remaining = Math.max(0, items.length - shown.length);
  return <div className="lf-zone-observations">
    <div className="lf-obs-heading">{t("map.associatedObservations")} <b>{items.length || expectedCount}</b></div>
    {loading && <small className="lf-note">{t("common.loading")}</small>}
    {!loading && failed && <small className="lf-note">{t("common.unavailable")}</small>}
    {!loading && !failed && !shown.length && <small className="lf-note">{t("map.noAssociatedObservations")}</small>}
    {shown.length > 0 && <ul className="lf-obs-list">
      {shown.map((observation, index) => <li key={`${observation.detection_id}-${observation.cluster_id || index}`}>
        <span className="lf-obs-time">{formatUtc(observation.acq_datetime_utc)}</span>
        <span className="lf-obs-id">{observation.detection_id}</span>
        <span className="lf-obs-meta">{observation.satellite || 'FIRMS'} · {observation.frp_mw != null ? `${Number(observation.frp_mw).toFixed(1)} MW` : '—'} · {confidenceText(observation.confidence_class, tStatus, t("common.unknown"))}</span>
        <span className="lf-obs-coord">{observation.latitude != null && observation.longitude != null ? `${Number(observation.latitude).toFixed(3)}, ${Number(observation.longitude).toFixed(3)}` : '—'}</span>
      </li>)}
    </ul>}
    {items.length > 0 && <small className="lf-note">{t("map.showingObservations").replace('{shown}', String(shown.length)).replace('{total}', String(items.length))}</small>}
    {remaining > 0 && <div className="lf-obs-actions" onMouseDown={(event) => event.stopPropagation()} onClick={(event) => event.stopPropagation()}>
      <button type="button" className="lf-obs-more" onClick={() => setVisibleCount((count) => count + 30)}>
        {t("map.showMoreObservations").replace('{remaining}', String(remaining))}
      </button>
      <button type="button" className="lf-obs-more" onClick={() => setVisibleCount(items.length)}>
        {t("map.showAllObservations")}
      </button>
    </div>}
  </div>;
}

function ZonePopupContent({ zone }: { zone: IncidentZone }) {
  const { t, tStatus } = useI18n();
  return <div className="lf-popup lf-zone-popup">
    <div className="lf-popup-eyebrow">{t("map.p01Zone")} · FIRMS</div>
    <b>{zone.id}</b>
    <div className="lf-popup-grid">
      <span>{t("common.priority")}</span><span>{tStatus(zone.priority)}</span>
      <span>{t("clusters.observations")}</span><span>{zone.observationCount}</span>
      <span>{t("map.firstObservation")}</span><span>{formatUtc(zone.firstObservation)}</span>
      <span>{t("map.latestObservation")}</span><span>{formatUtc(zone.lastObservation)}</span>
      <span>{t("map.estimatedArea")}</span><span>{zone.estimatedAreaKm2 != null ? `${zone.estimatedAreaKm2.toFixed(1)} km²` : t("common.unavailable")}</span>
      <span>{t("common.source")}</span><span>FIRMS → P01 DBSCAN</span>
    </div>
    <small className="lf-note">{t("map.zoneGeometryNote")}</small>
    <SatelliteEvidencePanel
      source={zone.source}
      sourceDataset={zone.sourceDataset}
      sourceLabel={zone.source}
      observationId={zone.id}
      acquiredAt={zone.firstObservation}
      latitude={zone.coordinate[0]}
      longitude={zone.coordinate[1]}
      frpMw={zone.frpMedianMw}
    />
    <ZoneObservationList incidentId={zone.id} expectedCount={zone.observationCount} />
  </div>;
}

export function MapPanel({ focus, selectedDetection, onDetectionSelect, detections, zones = [], onSendDrone, onClearSelection, route, full = false, depots, routePath, spreads = [], geofences, uavEvidence, missionRoute }: {
  focus: Coordinate | null;
  selectedDetection: string | null;
  onDetectionSelect: (item: Detection) => void;
  detections: Detection[];
  zones?: IncidentZone[];
  onSendDrone?: (item: Detection) => void;
  onClearSelection?: () => void;
  route?: MapRoute;
  full?: boolean;
  depots?: DepotMarker[];
  routePath?: RouteLatLng;
  spreads?: P2SpreadForecast[];
  geofences?: any;
  uavEvidence?: UavMissionEvidence | null;
  missionRoute?: MissionRoute | null;
}) {
  const { t, tStatus } = useI18n();
  const [showDetections, setShowDetections] = useState(false);
  const [showZones, setShowZones] = useState(true);
  const [showSpread, setShowSpread] = useState(true);
  const [showUav, setShowUav] = useState(true);
  const [showMissionRoute, setShowMissionRoute] = useState(true);
  const [showDepots, setShowDepots] = useState(false);
  const [showGeofences, setShowGeofences] = useState(false);
  const [zoom, setZoom] = useState(6);
  const depotList = useMemo(() => (depots && depots.length ? depots : candidateDepots).filter(d => isValidCoordinate(d.coord)), [depots]);
  const selectedItem = selectedDetection ? detections.find((item) => item.id === selectedDetection) : undefined;

  const routeLatLngs = useMemo(() => {
    if (routePath?.coordinates?.length) return routePath.coordinates.filter(isValidCoordinate);
    if (!route || !route.waypoints?.length) return [] as Coordinate[];
    // fallback: cannot map schematic x/y safely without context; no route drawn
    return [] as Coordinate[];
  }, [routePath, route]);
  const routeProgress = routePath?.progress ?? route?.progress ?? 0;
  const routeFeasible = routePath?.feasible ?? route?.feasible ?? true;
  const routePhase = routePath?.phase ?? route?.phase;
  const missionWaypoints = useMemo(() => (missionRoute ? (missionRoute.waypoints || []).filter((w) => Number.isFinite(w.latitude) && Number.isFinite(w.longitude)) : []), [missionRoute]);
  const missionRouteCoords = missionWaypoints.length > 1 ? missionWaypoints.map((w) => [w.latitude, w.longitude] as Coordinate) : [];
  const missionCoveragePolygon = useMemo(() => (missionRoute?.coveragePolygon || []).filter((pt) => Array.isArray(pt) && Number.isFinite(pt[0]) && Number.isFinite(pt[1])) as Coordinate[], [missionRoute]);
  const hasMissionRoute = missionRouteCoords.length > 1;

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

  const showZoneLabels = zoom >= 6;
  const showZoneCounts = zoom >= 9;
  const hasUavRoute = routeLatLngs.length > 1 || Boolean(drone);

  return (
    <div className={"map-visual " + (full ? "map-visual-full" : "") }>
      <div className="map-art map-leaflet">
        <MapContainer center={[28.7, 2.5]} zoom={6} minZoom={4} maxZoom={14} scrollWheelZoom={true} style={{ height: '100%', width: '100%' }} zoomControl={false}>
          <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <FocusController focus={focus} selected={selectedDetection} detections={detections} zones={zones} depots={depotList} />
          <FitZones zones={zones} enabled={!focus && !selectedDetection} />
          <ZoomWatcher onZoom={setZoom} />
          <ZoomControls zones={zones} />

          {showZones && zones.filter(zone => isValidCoordinate(zone.coordinate)).map((zone) => {
            const priorityColor = priorityColors[zone.priority];
            const bbox = zone.bbox;
            const bounds = bbox ? [[bbox.min_latitude, bbox.min_longitude], [bbox.max_latitude, bbox.max_longitude]] as [[number, number], [number, number]] : null;
            const label = showZoneLabels ? zoneLabel(zone.id) : undefined;
            const count = Number(zone.observationCount || zone.clusterNodeCount || 1);
            // Orange ring: radius based on cluster size / detection count (meters). Distinct from depots.
            const radiusM = Math.max(1200, Math.min(18000, 1200 + (count * 220) + (Number(zone.estimatedAreaKm2 || 0) * 180)));
            return <Fragment key={zone.id + '-zone'}>
              {bounds && <Rectangle bounds={bounds} pathOptions={{ color: priorityColor, weight: zoom >= 8 ? 1.1 : 0.9, opacity: 0.35, fillColor: priorityColor, fillOpacity: zoom >= 8 ? 0.05 : 0.03, dashArray: '5 4' }}>
                <Popup><ZonePopupContent zone={zone} /></Popup>
              </Rectangle>}
              <Circle center={[zone.coordinate[0], zone.coordinate[1]]} radius={radiusM} pathOptions={{ color: '#FF8733', weight: 2.5, opacity: 0.95, fillColor: '#FF8733', fillOpacity: 0.08 }}>
                <Popup><ZonePopupContent zone={zone} /></Popup>
                {showZoneLabels && <Tooltip permanent direction="top" offset={[0, -10]} className="cluster-ring-tooltip">
                  <span>{label} ({count})</span>
                </Tooltip>}
              </Circle>
              <CircleMarker center={[zone.coordinate[0], zone.coordinate[1]]} radius={zoom >= 9 ? 6 : 5} pathOptions={{ color: '#FFB36B', weight: 2, fillColor: '#FF8733', fillOpacity: 0.95 }}>
                <Popup><ZonePopupContent zone={zone} /></Popup>
                {showZoneCounts && <Tooltip direction="bottom" offset={[0, 8]} opacity={0.95}><span className="lf-tooltip">{count} detections</span></Tooltip>}
              </CircleMarker>
            </Fragment>;
          })}

          {showSpread && spreads.map((spread) => (spread?.geometry ? <GeoJSON
            key={`${spread.incident_id}-${spread.horizon_hours}-p2`}
            data={spread.geometry as any}
            style={{ color: '#6d28d9', weight: 2, opacity: 0.95, fillColor: '#a855f7', fillOpacity: 0.25 }}
            onEachFeature={(_feature: any, layer: any) => {
              layer.bindPopup(`<div class="lf-popup"><div class="lf-popup-eyebrow">P2 · ${t("evidence.prediction")}</div><b>${spread.incident_id}</b><div class="lf-popup-grid"><span>${t("evidence.predictionSource")}</span><span>${spread.source || "P2 FireFuture"}</span><span>${t("evidence.forecastHorizon")}</span><span>T+${spread.horizon_hours} h</span><span>${t("evidence.modelStatus")}</span><span>${spread.modelStatus || spread.status || "—"}</span><span>${t("evidence.generatedAt")}</span><span>${spread.generatedAt || "—"}</span><span>${t("map.scenarioArea")}</span><span>${spread.scenario_area_km2 != null ? spread.scenario_area_km2.toFixed(1) + ' km²' : '—'}</span><span>${t("common.source")}</span><span>${t("map.p2Scenario")}</span></div><small class="lf-note">${t("map.p2NotValidated")}</small></div>`);
            }}
          /> : null))}

          {showDetections && detections.filter(item => isValidCoordinate(item.coordinate)).map((item, index) => (
            <CircleMarker key={`${item.id}-${item.coordinate[0]}-${item.coordinate[1]}-${item.acquired}-${index}`} center={[item.coordinate[0], item.coordinate[1]]} radius={zoom >= 10 ? 5 : zoom >= 8 ? 4 : 3} pathOptions={{ className: 'lf-detection-marker', color: '#ffd4a8', weight: 1, fillColor: '#ff913f', fillOpacity: 0.95 }}>
              <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("map.thermalObs")} · {t("evidence.satellite")}</div><b>{item.id}</b><SatelliteEvidencePanel source={item.source || "FIRMS"} sourceDataset={item.sourceDataset} sourceLabel="FIRMS" observationId={item.id} acquiredAt={item.acquired} latitude={item.coordinate[0]} longitude={item.coordinate[1]} frpMw={item.frp} confidence={item.confidence} /><div className="lf-popup-grid"><span>{t("common.priority")}</span><span>{tStatus(item.priority)}</span><span>{t("map.confidenceValue")}</span><span>{confidenceText(item.confidence, tStatus, t("common.unknown"))}</span><span>{t("evidence.frp")}</span><span>{item.frp.toFixed(1)} MW</span><span>{t("evidence.coordinates")}</span><span>{item.coordinate[0].toFixed(3)}, {item.coordinate[1].toFixed(3)}</span></div>{onSendDrone && <button className="lf-popup-action" onClick={() => onSendDrone(item)}>{t("common.openMission")}</button>}</div></Popup>
              {zoom >= 9 && <Tooltip direction="top" offset={[0,-6]} opacity={0.95}><span className="lf-tooltip">{item.satellite} · {item.id}</span></Tooltip>}
            </CircleMarker>
          ))}

          {showDepots && depotList.map((depot) => (
            <Marker key={depot.id} position={[depot.coord[0], depot.coord[1]]} icon={makeIcon('depot', '#36C5D9', depot.name)}>
              <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("map.depotsLabel")}</div><b>{depot.name}</b><div className="lf-popup-grid"><span>ID</span><span>{depot.id}</span><span>Lat/Lng</span><span>{depot.coord[0].toFixed(4)}, {depot.coord[1].toFixed(4)}</span><span>{t("common.status")}</span><span>{t("common.unverifiedCandidate")}</span></div></div></Popup>
            </Marker>
          ))}

          {showMissionRoute && missionRoute && missionRouteCoords.length > 1 && (
            <>
              {missionCoveragePolygon.length >= 3 && <Polygon positions={missionCoveragePolygon.map(p => [p[0], p[1]] as [number, number])} pathOptions={{ color: '#36C5D9', weight: 1.5, opacity: 0.75, fillColor: '#36C5D9', fillOpacity: 0.10, dashArray: '6 4' }} />}
              {missionRoute.depotCoord && Number.isFinite(missionRoute.depotCoord[0]) && Number.isFinite(missionRoute.depotCoord[1]) && (
                <>
                  <Polyline positions={[[missionRoute.depotCoord[0], missionRoute.depotCoord[1]], missionRouteCoords[0]]} pathOptions={{ color: '#EF4444', weight: 4, opacity: 0.95, dashArray: '8 6' }} />
                  <Polyline positions={[missionRouteCoords[missionRouteCoords.length - 1], [missionRoute.depotCoord[0], missionRoute.depotCoord[1]]]} pathOptions={{ color: '#EF4444', weight: 4, opacity: 0.95, dashArray: '8 6' }} />
                  <CircleMarker center={[missionRoute.depotCoord[0], missionRoute.depotCoord[1]]} radius={7} pathOptions={{ color: '#EF4444', fillColor: '#7f1d1d', fillOpacity: 1, weight: 2 }}>
                    <Tooltip permanent direction="top" offset={[0, -8]} className="mission-wp-tooltip"><span>{missionRoute.depotName || t('common.depot')}</span></Tooltip>
                    <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t('mission.transitEstimated')}</div><b>{missionRoute.depotName || missionRoute.depotId || t('common.depot')}</b><div className="lf-popup-grid"><span>{t('common.depot')}</span><span>{missionRoute.depotId || '—'}</span><span>{t('evidence.coordinates')}</span><span>{missionRoute.depotCoord[0].toFixed(4)}, {missionRoute.depotCoord[1].toFixed(4)}</span></div><small className="lf-note">{t('mission.transitNote')}</small></div></Popup>
                  </CircleMarker>
                </>
              )}
              <Polyline positions={missionRouteCoords} pathOptions={{ color: '#36C5D9', weight: 3, opacity: 0.95 }} />
              {missionWaypoints.map((w, idx) => {
                const isStart = idx === 0;
                const isEnd = idx === missionWaypoints.length - 1;
                const label = isStart ? t("mission.start") : isEnd ? t("mission.destination") : `#${w.seq}`;
                const radius = isStart || isEnd ? 8 : 6;
                return (
                  <CircleMarker key={`mission-wp-${w.seq}-${idx}`} center={[w.latitude, w.longitude]} radius={radius} pathOptions={{ color: '#36C5D9', fillColor: isStart || isEnd ? '#0ea5b7' : '#36C5D9', fillOpacity: 0.95, weight: 2 }}>
                    <Tooltip permanent direction="top" offset={[0, -8]} className="mission-wp-tooltip"><span>{label}</span></Tooltip>
                    <Popup><div className="lf-popup"><div className="lf-popup-eyebrow">{t("mission.route")} · {t("evidence.uav")}</div><b>{label}</b><div className="lf-popup-grid"><span>{t("mission.missionId")}</span><span>{missionRoute.missionId}</span><span>{t("mission.incident")}</span><span>{missionRoute.incidentId}</span><span>{t("mission.status")}</span><span>{tStatus(missionRoute.status)}</span><span>{t("mission.waypoint")}</span><span>#{w.seq} ({w.kind})</span><span>{t("evidence.coordinates")}</span><span>{w.latitude.toFixed(4)}, {w.longitude.toFixed(4)}</span><span>{t("mission.coverage")}</span><span>{missionRoute.coveragePct != null ? `${Number(missionRoute.coveragePct).toFixed(1)} %` : '—'}</span></div></div></Popup>
                  </CircleMarker>
                );
              })}
            </>
          )}
          {showUav && routeLatLngs.length > 1 && <>
            <Polyline positions={routeLatLngs.map(c=>[c[0],c[1]] as [number,number])} pathOptions={{ color: routeFeasible ? '#FF8733' : '#EF4444', weight: 2, opacity: 0.45, dashArray: '8 8' }} />
            {progressLine.length > 1 && <Polyline positions={progressLine.map(c=>[c[0],c[1]] as [number,number])} pathOptions={{ color: routeFeasible ? '#36C5D9' : '#EF4444', weight: 3, opacity: 0.95 }} />}
            <CircleMarker center={[routeLatLngs[0][0], routeLatLngs[0][1]]} radius={5} pathOptions={{color:'#36C5D9',fillColor:'#36C5D9',fillOpacity:1,weight:2}}><Popup><div className="lf-popup"><b>{t("common.depotReturn")}</b></div></Popup></CircleMarker>
            {routeLatLngs.slice(1,-1).map((p,i)=>(<CircleMarker key={i} center={[p[0],p[1]]} radius={5} pathOptions={{color:i===0?'#FF8733':'#E8EEF5',fillColor:i===0?'#FF8733':'#E8EEF5',fillOpacity:0.9,weight:2}}><Popup><div className="lf-popup"><b>{i===0?t('map.incidentTarget'):t('map.inspectionWaypoint')}</b></div></Popup></CircleMarker>))}
          </>}
          {showUav && drone && routeFeasible && <Marker position={[drone.pos[0], drone.pos[1]]} icon={makeIcon('drone', '#36C5D9', undefined, drone.heading)}><Popup><div className="lf-popup"><UavEvidencePanel source={t("evidence.uav")} missionId={uavEvidence?.missionId || "-"} incidentId={uavEvidence?.incidentId || "-"} status={uavEvidence?.status || "SIMULATED"} platform={uavEvidence?.platform || "Atlas-Recon-X1"} latitude={drone.pos[0]} longitude={drone.pos[1]} sensorSwathM={uavEvidence?.sensorSwathM} assessment={uavEvidence?.assessment} /><div className="lf-popup-grid"><span>{t("common.phase")}</span><span>{routePhase || t("map.inFlight")}</span><span>{t("common.progress")}</span><span>{Math.round(routeProgress*100)}%</span></div><small className="lf-note">{t("common.simulatedPosition")}</small></div></Popup></Marker>}

          {showGeofences && geofences && <GeoJSON data={geofences} style={(feature: any) => {
            const p = feature?.properties?.priority || '';
            const color = p === 'CRITICAL' ? '#EF4444' : p === 'HIGH' ? '#FF8733' : '#36C5D9';
            return { color, weight: 1.5, fillColor: color, fillOpacity: 0.10, dashArray: '6 4' };
          }} onEachFeature={(feature: any, layer: any) => {
            const pr = feature?.properties || {};
            layer.bindPopup(`<div class="lf-popup"><div class="lf-popup-eyebrow">${t("map.geofences")}</div><b>${pr.name || pr.zone_id || t('map.geofence')}</b><div class="lf-popup-grid"><span>ID</span><span>${pr.zone_id || '-'}</span><span>${t("common.category")}</span><span>${pr.category || '-'}</span><span>${t("common.priority")}</span><span>${tStatus(pr.priority)}</span></div></div>`);
          }} />}
        </MapContainer>
      </div>

      <div className="map-overlay-grid" />
      {!full && selectedItem && onSendDrone && <aside className="map-selection-card"><div className="map-selection-top"><div><small>{t("map.selectedIncident")}</small><b>{selectedItem.satellite} · {selectedItem.id}</b><div style={{ marginTop: 6 }}><EvidenceBadge kind="satellite" /></div></div>{onClearSelection && <button className="map-selection-close" onClick={onClearSelection} aria-label={t("map.closeSelection")}><X size={14} /></button>}</div><div className="map-selection-meta"><PriorityBadge level={selectedItem.priority} /><span>{selectedItem.frp.toFixed(1)} MW · {confidenceText(selectedItem.confidence, tStatus, t("common.unknown"))}</span></div><button className="primary-button" onClick={() => onSendDrone(selectedItem)}><Plane size={15} />{t("common.openMission")}</button><small className="map-selection-note">{t("map.simStartsAfterP4")}</small></aside>}

      <div className="map-layer-switcher" aria-label={t("map.layers")}>
        <button className={showDetections ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowDetections(!showDetections)} aria-pressed={showDetections}><span className="layer-dot layer-orange" />{t("evidence.satellite")}</button>
        <button className={showZones ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowZones(!showZones)} aria-pressed={showZones}><span className="layer-dot layer-gold" />{t("map.zonesP01")}</button>
        {spreads.length > 0 && <button className={showSpread ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowSpread(!showSpread)} aria-pressed={showSpread}><span className="layer-dot layer-violet" />{t("evidence.prediction")}</button>}
        {hasUavRoute && <button className={showUav ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowUav(!showUav)} aria-pressed={showUav}><span className="layer-dot layer-cyan" />{t("evidence.uav")} · {t("evidence.simulated")}</button>}
        {hasMissionRoute && <button className={showMissionRoute ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowMissionRoute(!showMissionRoute)} aria-pressed={showMissionRoute}><span className="layer-dot layer-cyan" />{t("mission.route")} · {tStatus(missionRoute?.status || 'PLANNED')}</button>}
        <button className={showDepots ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowDepots(!showDepots)} aria-pressed={showDepots}><span className="layer-dot layer-cyan" />{t("map.depots")}</button>
        {geofences && <button className={showGeofences ? 'layer-chip selected' : 'layer-chip'} onClick={() => setShowGeofences(!showGeofences)} aria-pressed={showGeofences}><span className="layer-dot layer-red" />{t("map.geofences")}</button>}
      </div>
      <div className="map-scale">{t("map.algeria")} <span /> OSM</div>
      <div className="map-caption"><span className="map-caption-pulse" />OpenStreetMap / FIRMS / P1-P2 {spreads.length > 0 ? `· ${t("map.p2Scenario")}` : ''}</div>
    </div>
  );
}
