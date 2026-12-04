import { useEffect, useState } from "react";
import { Crosshair, Maximize2, Minus, Plane, Plus, X } from "lucide-react";
import type { Coordinate, Detection, IncidentCluster, MapRoute } from "../../types";
import { priorityColors } from "../../features/incidents/priority";
import { PriorityBadge } from "../incidents/PriorityBadge";
import { mapPositions } from "./mapLocations";

const cityLabels = [
  { name: "Algiers", x: 43, y: 43 },
  { name: "Tizi Ouzou", x: 61, y: 37 },
  { name: "Béjaïa", x: 74, y: 45 },
  { name: "Jijel", x: 82, y: 46 },
  { name: "Sétif", x: 71, y: 57 },
  { name: "Batna", x: 68, y: 77 },
];

export function MapPanel({ focus, selectedDetection, onDetectionSelect, detections, clusters, onSendDrone, onClearSelection, route, full = false }: {
  focus: Coordinate | null;
  selectedDetection: string | null;
  onDetectionSelect: (item: Detection) => void;
  detections: Detection[];
  clusters: IncidentCluster[];
  onSendDrone?: (item: Detection) => void;
  onClearSelection?: () => void;
  route?: MapRoute;
  full?: boolean;
}) {
  const [showDetections, setShowDetections] = useState(true);
  const [showClusters, setShowClusters] = useState(true);
  const [showPriority, setShowPriority] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [highlightRegion, setHighlightRegion] = useState<string | null>(null);

  useEffect(() => {
    if (!focus || detections.length === 0) return;
    const nearest = detections.reduce((best, item) => {
      const distance = Math.hypot(item.coordinate[0] - focus[0], item.coordinate[1] - focus[1]);
      return distance < best.distance ? { region: item.region, distance } : best;
    }, { region: detections[0].region, distance: Number.POSITIVE_INFINITY });
    setHighlightRegion(nearest.region);
  }, [focus, detections]);

  function positionFor(item: Detection) {
    const base = mapPositions[item.region] || { x: 50, y: 50 };
    const neighbors = detections.filter((entry) => entry.region === item.region);
    const index = neighbors.indexOf(item);
    const offset = (index - (neighbors.length - 1) / 2) * 2.4;
    return { x: base.x + offset, y: base.y + offset * 0.45 };
  }

  const selectedItem = selectedDetection ? detections.find((item) => item.id === selectedDetection) : undefined;
  const routePoints = route?.waypoints?.length ? route.waypoints : route ? [route.from, route.to] : [];
  const routeLengths = routePoints.slice(1).map((point, index) => Math.hypot(point.x - routePoints[index].x, point.y - routePoints[index].y));
  const routeTotalLength = routeLengths.reduce((total, length) => total + length, 0);
  const routePoint = route && routePoints.length > 1 ? (() => {
    if (routeTotalLength === 0) return routePoints[0];
    let remaining = routeTotalLength * route.progress;
    for (let index = 0; index < routeLengths.length; index += 1) {
      const length = routeLengths[index];
      if (remaining <= length || index === routeLengths.length - 1) {
        const ratio = length === 0 ? 0 : remaining / length;
        return { x: routePoints[index].x + (routePoints[index + 1].x - routePoints[index].x) * ratio, y: routePoints[index].y + (routePoints[index + 1].y - routePoints[index].y) * ratio };
      }
      remaining -= length;
    }
    return routePoints[routePoints.length - 1];
  })() : null;
  const routeProgressPoints = route && routePoints.length > 1 ? (() => {
    if (route.progress <= 0) return `${routePoints[0].x},${routePoints[0].y}`;
    const points = [`${routePoints[0].x},${routePoints[0].y}`];
    if (routeTotalLength === 0) return points.join(" ");
    let remaining = routeTotalLength * route.progress;
    for (let index = 0; index < routeLengths.length; index += 1) {
      const length = routeLengths[index];
      if (remaining >= length && index < routeLengths.length - 1) {
        points.push(`${routePoints[index + 1].x},${routePoints[index + 1].y}`);
        remaining -= length;
        continue;
      }
      const ratio = length === 0 ? 0 : Math.max(0, Math.min(1, remaining / length));
      points.push(`${routePoints[index].x + (routePoints[index + 1].x - routePoints[index].x) * ratio},${routePoints[index].y + (routePoints[index + 1].y - routePoints[index].y) * ratio}`);
      break;
    }
    return points.join(" ");
  })() : null;

  return (
    <div className={"map-visual " + (full ? "map-visual-full" : "")}>
      <div className="map-art" style={{ transform: "scale(" + zoom + ")" }}>
        <img className="map-image" src="/assets/algeria-schematic.svg" alt="Schematic national map of Algeria; boundaries are illustrative" />
        <div className="map-region-tint" />
        {showPriority && clusters.map((cluster) => {
          const point = mapPositions[cluster.region] || { x: 50, y: 50 };
          const color = priorityColors[cluster.priority];
          return <div key={cluster.id} className="map-priority-zone" style={{ left: point.x + "%", top: point.y + "%", borderColor: color, background: color + "22", boxShadow: "0 0 34px " + color + "19" }} />;
        })}
        {showClusters && clusters.map((cluster) => {
          const point = mapPositions[cluster.region] || { x: 50, y: 50 };
          return <div key={cluster.id + "-cluster"} className="map-cluster-ring" style={{ left: point.x + "%", top: point.y + "%", borderColor: "#d1aa61" }} />;
        })}
        {route && routePoints.length > 1 && <svg className={"flight-route-overlay " + (!route.feasible ? "flight-route-overlay-blocked" : "")} viewBox="0 0 100 100" preserveAspectRatio="none" aria-label="Simulated depot to incident, inspection and return route"><polyline className="flight-route-candidate" points={routePoints.map((point) => `${point.x},${point.y}`).join(" ")} /><polyline className="flight-route-progress" points={routeProgressPoints || `${routePoints[0].x},${routePoints[0].y}`} /><circle className="flight-route-origin" cx={routePoints[0].x} cy={routePoints[0].y} r="1.7" />{routePoints.slice(1, -1).map((point, index) => <circle key={`route-stop-${index}`} className={index === 0 ? "flight-route-incident" : "flight-route-inspection"} cx={point.x} cy={point.y} r="1.7" />)}<circle className="flight-route-return" cx={routePoints[routePoints.length - 1].x} cy={routePoints[routePoints.length - 1].y} r="1.9" /></svg>}
        {cityLabels.map((label) => <span key={label.name} className="city-label" style={{ left: label.x + "%", top: label.y + "%" }}><i />{label.name}</span>)}
        {showDetections && detections.map((item) => {
          const point = positionFor(item);
          const active = selectedDetection === item.id || highlightRegion === item.region;
          return <button key={item.id} className={"map-observation map-observation-" + item.priority.toLowerCase() + " " + (active ? "map-observation-active" : "")} style={{ left: point.x + "%", top: point.y + "%", zIndex: active ? 6 : 4 }} title={item.region + " · " + item.id + " · " + item.frp.toFixed(1) + " MW"} aria-label={"Select " + item.region + " observation " + item.id} onClick={() => onDetectionSelect(item)}><span className="map-observation-core" /><span className="map-observation-label">{item.region}<small>{item.frp.toFixed(1)} MW</small></span></button>;
        })}
        {route?.feasible && routePoint && route.progress > 0 && <div className="flight-drone-marker" style={{ left: routePoint.x + "%", top: routePoint.y + "%" }} aria-label="Simulated drone position"><Plane size={14} /></div>}
      </div>
      <div className="map-overlay-grid" />
      {!full && selectedItem && onSendDrone && <aside className="map-selection-card"><div className="map-selection-top"><div><small>CANDIDATE HOTSPOT</small><b>{selectedItem.region}</b></div>{onClearSelection && <button className="map-selection-close" onClick={onClearSelection} aria-label="Close selected hotspot"><X size={14} /></button>}</div><div className="map-selection-meta"><PriorityBadge level={selectedItem.priority} /><span>{selectedItem.frp.toFixed(1)} MW · {selectedItem.confidence}</span></div><button className="primary-button" onClick={() => onSendDrone(selectedItem)}><Plane size={15} />Send demo drone</button><small className="map-selection-note">Starts a mission simulation after the P04 safety check.</small></aside>}
      <div className="map-layer-switcher" aria-label="Map layers">
        <button className={showDetections ? "layer-chip selected" : "layer-chip"} onClick={() => setShowDetections(!showDetections)} aria-pressed={showDetections}><span className="layer-dot layer-orange" />Thermal observations</button>
        <button className={showClusters ? "layer-chip selected" : "layer-chip"} onClick={() => setShowClusters(!showClusters)} aria-pressed={showClusters}><span className="layer-dot layer-gold" />Candidate incidents</button>
        <button className={showPriority ? "layer-chip selected" : "layer-chip"} onClick={() => setShowPriority(!showPriority)} aria-pressed={showPriority}><span className="layer-dot layer-red" />Risk areas</button>
      </div>
      <div className="map-tools">
        <button aria-label="Center map" title="Center map" onClick={() => { setHighlightRegion(null); setZoom(1); }}><Crosshair size={15} /></button>
        <button aria-label="Zoom out" title="Zoom out" onClick={() => setZoom((value) => Math.max(1, value - 0.12))}><Minus size={15} /></button>
        <button aria-label="Zoom in" title="Zoom in" onClick={() => setZoom((value) => Math.min(1.48, value + 0.12))}><Plus size={15} /></button>
        <button aria-label="Expand map" title="Expand map" onClick={(event) => { const mapElement = event.currentTarget.closest(".map-visual"); if (mapElement && !document.fullscreenElement) void mapElement.requestFullscreen(); else if (document.fullscreenElement) void document.exitFullscreen(); }}><Maximize2 size={15} /></button>
      </div>
      <div className="map-scale">NORTH ALGERIA <span /> 100 KM</div>
      <div className="map-caption"><span className="map-caption-pulse" />Scenario replay · schematic boundary</div>
    </div>
  );
}
