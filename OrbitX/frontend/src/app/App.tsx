import { useEffect, useMemo, useState, type ComponentType, type FormEvent, type ReactNode } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Check,
  ChevronDown,
  ChevronRight,
  CircleDot,
  Clock3,
  Crosshair,
  Database,
  Filter,
  Layers2,
  LayoutDashboard,
  Map,
  MapPin,
  MapPinned,
  Maximize2,
  Menu,
  Minus,
  MoreHorizontal,
  Navigation,
  Plane,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Satellite,
  Shield,
  ShieldAlert,
  SlidersHorizontal,
  Target,
  Wind,
  Route,
  ShieldCheck,
  Flame,
  X,
} from "lucide-react";
import "./app.css";

type Coordinate = [number, number];
type Page = "overview" | "map" | "detections" | "clusters" | "priorities" | "spread" | "missions";
type Priority = "Critical" | "High" | "Medium" | "Low";

type Detection = {
  id: string;
  region: string;
  coordinate: Coordinate;
  satellite: string;
  frp: number;
  confidence: string;
  brightness: number;
  acquired: string;
  priority: Priority;
};

type AlertItem = {
  id: string;
  region: string;
  municipality: string;
  coordinate: Coordinate;
  priority: Priority;
  count: number;
  latest: string;
  reason: string;
  cluster: string;
};

type Mission = {
  id: string;
  name: string;
  target: string;
  asset: string;
  planned: string;
  status: "Pending" | "Approved" | "In progress" | "Completed";
  objective: string;
};

const detections: Detection[] = [
  { id: "OBS-DEMO-01", region: "Tizi Ouzou", coordinate: [36.712, 4.052], satellite: "Scenario replay", frp: 18.4, confidence: "High", brightness: 336.8, acquired: "T+00:18", priority: "High" },
  { id: "OBS-DEMO-02", region: "Bejaia", coordinate: [36.748, 5.064], satellite: "Scenario replay", frp: 12.1, confidence: "Nominal", brightness: 329.1, acquired: "T+00:22", priority: "Medium" },
  { id: "OBS-DEMO-03", region: "Bouira", coordinate: [36.375, 3.902], satellite: "Scenario replay", frp: 27.6, confidence: "High", brightness: 342.7, acquired: "T+00:31", priority: "Critical" },
  { id: "OBS-DEMO-04", region: "Jijel", coordinate: [36.811, 5.768], satellite: "Scenario replay", frp: 8.6, confidence: "Nominal", brightness: 321.4, acquired: "T+00:39", priority: "Medium" },
  { id: "OBS-DEMO-05", region: "Batna", coordinate: [35.554, 6.168], satellite: "Scenario replay", frp: 31.8, confidence: "High", brightness: 348.2, acquired: "T+00:46", priority: "High" },
  { id: "OBS-DEMO-06", region: "Tizi Ouzou", coordinate: [36.684, 4.119], satellite: "Scenario replay", frp: 14.2, confidence: "Nominal", brightness: 331.6, acquired: "T+00:52", priority: "High" },
  { id: "OBS-DEMO-07", region: "Medea", coordinate: [36.268, 2.754], satellite: "Scenario replay", frp: 6.9, confidence: "Low", brightness: 316.3, acquired: "T+00:58", priority: "Low" },
  { id: "OBS-DEMO-08", region: "Skikda", coordinate: [36.872, 6.901], satellite: "Scenario replay", frp: 16.7, confidence: "High", brightness: 334.5, acquired: "T+01:04", priority: "Medium" },
];

const alerts: AlertItem[] = [
  { id: "ALT-028", region: "Tizi Ouzou", municipality: "Ain El Hammam sector", coordinate: [36.712, 4.052], priority: "High", count: 11, latest: "T+00:18", reason: "Repeated detections across two overpasses", cluster: "CL-028" },
  { id: "ALT-024", region: "Bouira", municipality: "Tikjda forest edge", coordinate: [36.375, 3.902], priority: "Critical", count: 8, latest: "T+00:31", reason: "High sample FRP with dense nearby observations", cluster: "CL-024" },
  { id: "ALT-019", region: "Bejaia", municipality: "Akbou corridor", coordinate: [36.748, 5.064], priority: "Medium", count: 6, latest: "T+00:42", reason: "New group of scenario observations", cluster: "CL-019" },
  { id: "ALT-014", region: "Batna", municipality: "Aurès ridge", coordinate: [35.554, 6.168], priority: "High", count: 5, latest: "T+01:08", reason: "Illustrative perimeter expanded beyond its previous scenario area", cluster: "CL-014" },
];

const clusterData = [
  { id: "CL-028", region: "Tizi Ouzou", coordinate: [36.712, 4.052] as Coordinate, count: 11, extent: "4.8 km²", period: "08:12–09:42 UTC", priority: "High" as Priority, avgFrp: 16.8, density: "Dense" },
  { id: "CL-024", region: "Bouira", coordinate: [36.375, 3.902] as Coordinate, count: 8, extent: "3.1 km²", period: "07:48–09:31 UTC", priority: "Critical" as Priority, avgFrp: 24.2, density: "Very dense" },
  { id: "CL-019", region: "Bejaia", coordinate: [36.748, 5.064] as Coordinate, count: 6, extent: "2.6 km²", period: "08:54–09:38 UTC", priority: "Medium" as Priority, avgFrp: 11.4, density: "Moderate" },
  { id: "CL-014", region: "Batna", coordinate: [35.554, 6.168] as Coordinate, count: 5, extent: "2.1 km²", period: "06:50–09:08 UTC", priority: "High" as Priority, avgFrp: 22.7, density: "Moderate" },
];

const initialMissions: Mission[] = [
  { id: "DEMO-MSN-014", name: "Eastern ridge reconnaissance", target: "Tizi Ouzou · CL-028", asset: "Atlas-Recon-X1", planned: "Scenario replay", status: "In progress", objective: "Visual perimeter check" },
  { id: "MSN-013", name: "Bouira perimeter check", target: "Bouira · CL-024", asset: "Atlas-Recon-X1", planned: "Scenario T+01:15", status: "Pending", objective: "Assess access and smoke direction" },
  { id: "MSN-012", name: "Akbou follow-up", target: "Bejaia · CL-019", asset: "Atlas-Recon-X1", planned: "Scenario T+02:00", status: "Pending", objective: "Confirm repeat observations" },
];

const pageLabels: Record<Page, string> = {
  overview: "Overview",
  map: "National map",
  detections: "Observations",
  clusters: "Incident intelligence",
  priorities: "Alert center",
  spread: "Fire spread",
  missions: "UAV missions",
};

const navGroups: { title: string; items: { id: Page; label: string; icon: ComponentType<{ size?: number; strokeWidth?: number }> }[] }[] = [
  { title: "Command", items: [{ id: "overview", label: "Overview", icon: LayoutDashboard }, { id: "map", label: "National map", icon: Map }] },
  { title: "Intelligence", items: [{ id: "clusters", label: "Incidents", icon: Layers2 }, { id: "spread", label: "Fire spread", icon: Navigation }, { id: "priorities", label: "Alert center", icon: ShieldAlert }] },
  { title: "Operations", items: [{ id: "missions", label: "UAV missions", icon: Plane }] },
];

const priorityColors: Record<Priority, string> = {
  Critical: "#ff625f",
  High: "#ff963d",
  Medium: "#e9bf56",
  Low: "#20aee7",
};

const activitySeries = [
  { day: "Mon", observations: 18 }, { day: "Tue", observations: 24 },
  { day: "Wed", observations: 20 }, { day: "Thu", observations: 34 },
  { day: "Fri", observations: 27 }, { day: "Sat", observations: 42 },
  { day: "Sun", observations: 36 },
];

const frpSeries = [
  { range: "0–10", count: 21, color: "#9eaaa3" },
  { range: "10–20", count: 32, color: "#d4ad55" },
  { range: "20–30", count: 18, color: "#f18b48" },
  { range: "30+", count: 9, color: "#ef625f" },
];

const mapPositions: Record<string, { x: number; y: number }> = {
  "Tizi Ouzou": { x: 62, y: 41 },
  "Bejaia": { x: 73, y: 49 },
  "Bouira": { x: 56, y: 54 },
  "Jijel": { x: 81, y: 50 },
  "Batna": { x: 69, y: 72 },
  "Medea": { x: 48, y: 59 },
  "Skikda": { x: 87, y: 46 },
};

const cityLabels = [
  { name: "Algiers", x: 43, y: 43 },
  { name: "Tizi Ouzou", x: 61, y: 37 },
  { name: "Béjaïa", x: 74, y: 45 },
  { name: "Jijel", x: 82, y: 46 },
  { name: "Sétif", x: 71, y: 57 },
  { name: "Batna", x: 68, y: 77 },
];

function distanceKm(from: Coordinate, to: Coordinate) {
  const radians = (value: number) => value * Math.PI / 180;
  const dLat = radians(to[0] - from[0]);
  const dLon = radians(to[1] - from[1]);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(radians(from[0])) * Math.cos(radians(to[0])) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function routeBearing(from: Coordinate, to: Coordinate) {
  const radians = (value: number) => value * Math.PI / 180;
  const y = Math.sin(radians(to[1] - from[1])) * Math.cos(radians(to[0]));
  const x = Math.cos(radians(from[0])) * Math.sin(radians(to[0])) - Math.sin(radians(from[0])) * Math.cos(radians(to[0])) * Math.cos(radians(to[1] - from[1]));
  return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
}

function PriorityBadge({ level }: { level: Priority }) {
  return <span className={"priority-badge priority-" + level.toLowerCase()}><span className="priority-dot" />{level}</span>;
}

function MetricCard({ title, value, note, icon: Icon }: {
  title: string; value: string; note: string; icon: ComponentType<{ size?: number; strokeWidth?: number }>;
}) {
  return (
    <article className="metric-card">
      <div className="metric-topline"><span>{title}</span><span className="metric-icon"><Icon size={17} /></span></div>
      <div className="metric-value-row"><strong>{value}</strong></div>
      <div className="metric-note">{note}</div>
    </article>
  );
}

function MapPanel({ focus, selectedDetection, onDetectionSelect, full = false }: {
  focus: Coordinate | null;
  selectedDetection: string | null;
  onDetectionSelect: (item: Detection) => void;
  full?: boolean;
}) {
  const [showDetections, setShowDetections] = useState(true);
  const [showClusters, setShowClusters] = useState(true);
  const [showPriority, setShowPriority] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [highlightRegion, setHighlightRegion] = useState<string | null>(null);

  useEffect(() => {
    if (!focus) return;
    const nearest = detections.reduce((best, item) => {
      const distance = Math.hypot(item.coordinate[0] - focus[0], item.coordinate[1] - focus[1]);
      return distance < best.distance ? { region: item.region, distance } : best;
    }, { region: detections[0].region, distance: Number.POSITIVE_INFINITY });
    setHighlightRegion(nearest.region);
  }, [focus]);

  function positionFor(item: Detection) {
    const base = mapPositions[item.region] || { x: 50, y: 50 };
    const neighbors = detections.filter((entry) => entry.region === item.region);
    const index = neighbors.indexOf(item);
    const offset = (index - (neighbors.length - 1) / 2) * 2.4;
    return { x: base.x + offset, y: base.y + offset * 0.45 };
  }

  return (
    <div className={"map-visual " + (full ? "map-visual-full" : "")}>
      <div className="map-art" style={{ transform: "scale(" + zoom + ")" }}>
        <img className="map-image" src="/assets/algeria-schematic.svg" alt="Schematic national map of Algeria; boundaries are illustrative" />
        <div className="map-region-tint" />
        {showPriority && clusterData.map((cluster) => {
          const point = mapPositions[cluster.region];
          return <div key={cluster.id} className="map-priority-zone" style={{ left: point.x + "%", top: point.y + "%", borderColor: priorityColors[cluster.priority], background: priorityColors[cluster.priority] + "22", boxShadow: "0 0 34px " + priorityColors[cluster.priority] + "19" }} />;
        })}
        {showClusters && clusterData.map((cluster) => {
          const point = mapPositions[cluster.region];
          return <div key={cluster.id + "-cluster"} className="map-cluster-ring" style={{ left: point.x + "%", top: point.y + "%", borderColor: "#d1aa61" }} />;
        })}
        {cityLabels.map((label) => <span key={label.name} className="city-label" style={{ left: label.x + "%", top: label.y + "%" }}><i />{label.name}</span>)}
        {showDetections && detections.map((item) => {
          const point = positionFor(item);
          const active = selectedDetection === item.id || highlightRegion === item.region;
          return <button key={item.id} className={"map-observation " + (active ? "map-observation-active" : "")} style={{ left: point.x + "%", top: point.y + "%", zIndex: active ? 6 : 4 }} title={item.region + " · " + item.id + " · " + item.frp.toFixed(1) + " MW"} aria-label={"Select " + item.region + " observation " + item.id} onClick={() => onDetectionSelect(item)}><span className="map-observation-core" /><span className="map-observation-label">{item.region}<small>{item.frp.toFixed(1)} MW</small></span></button>;
        })}
      </div>
      <div className="map-overlay-grid" />
      <div className="map-layer-switcher" aria-label="Map layers">
        <button className={showDetections ? "layer-chip selected" : "layer-chip"} onClick={() => setShowDetections(!showDetections)} aria-pressed={showDetections}><span className="layer-dot layer-orange" />Observations</button>
        <button className={showClusters ? "layer-chip selected" : "layer-chip"} onClick={() => setShowClusters(!showClusters)} aria-pressed={showClusters}><span className="layer-dot layer-gold" />Clusters</button>
        <button className={showPriority ? "layer-chip selected" : "layer-chip"} onClick={() => setShowPriority(!showPriority)} aria-pressed={showPriority}><span className="layer-dot layer-red" />Priority areas</button>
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

function ActivityChart() {
  const width = 640;
  const height = 188;
  const left = 42;
  const right = 14;
  const top = 12;
  const bottom = 30;
  const plotHeight = height - top - bottom;
  const plotWidth = width - left - right;
  const points = activitySeries.map((item, index) => ({
    ...item,
    x: left + index * (plotWidth / (activitySeries.length - 1)),
    y: top + ((50 - item.observations) / 50) * plotHeight,
  }));
  const linePath = points.map((point, index) => (index === 0 ? "M " : "L ") + point.x + " " + point.y).join(" ");
  const areaPath = linePath + " L " + points[points.length - 1].x + " " + (height - bottom) + " L " + points[0].x + " " + (height - bottom) + " Z";
  const ticks = [0, 15, 30, 45];
  return (
    <svg className="chart-svg" viewBox="0 0 640 188" role="img" aria-label="Illustrative sample observations by day">
      <defs><linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#e99552" stopOpacity=".27" /><stop offset="100%" stopColor="#e99552" stopOpacity=".015" /></linearGradient></defs>
      {ticks.map((tick) => { const y = top + ((50 - tick) / 50) * plotHeight; return <g key={tick}><line x1={left} y1={y} x2={width - right} y2={y} stroke="rgba(161, 169, 158, .15)" strokeDasharray="3 5" /><text x={left - 10} y={y + 4} textAnchor="end" className="chart-axis-label">{tick}</text></g>; })}
      <path d={areaPath} fill="url(#activityFill)" />
      <path d={linePath} fill="none" stroke="#e99552" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((point) => <g key={point.day}><circle cx={point.x} cy={point.y} r="4" fill="#e99552" stroke="#f5dfc7" strokeWidth="1.5"><title>{point.day}: {point.observations} sample observations</title></circle><text x={point.x} y={height - 7} textAnchor="middle" className="chart-axis-label">{point.day}</text></g>)}
    </svg>
  );
}

function FrpChart() {
  const width = 640;
  const height = 188;
  const top = 12;
  const bottom = 30;
  const left = 42;
  const right = 14;
  const plotHeight = height - top - bottom;
  const plotWidth = width - left - right;
  const barWidth = 52;
  const gap = (plotWidth - barWidth * frpSeries.length) / (frpSeries.length * 2);
  const ticks = [0, 10, 20, 30, 40];
  return (
    <svg className="chart-svg" viewBox="0 0 640 188" role="img" aria-label="Illustrative sample fire radiative power ranges in megawatts">
      {ticks.map((tick) => { const y = top + ((40 - tick) / 40) * plotHeight; return <g key={tick}><line x1={left} y1={y} x2={width - right} y2={y} stroke="rgba(161, 169, 158, .15)" strokeDasharray="3 5" /><text x={left - 10} y={y + 4} textAnchor="end" className="chart-axis-label">{tick}</text></g>; })}
      {frpSeries.map((item, index) => { const barHeight = (item.count / 40) * plotHeight; const x = left + gap + index * (barWidth + gap * 2); const y = height - bottom - barHeight; return <g key={item.range}><rect x={x} y={y} width={barWidth} height={barHeight} rx="6" fill={item.color} fillOpacity=".9"><title>{item.range} MW: {item.count} sample observations</title></rect><text x={x + barWidth / 2} y={height - 7} textAnchor="middle" className="chart-axis-label">{item.range}</text></g>; })}
    </svg>
  );
}

function ChartRow() {
  return (
    <div className="chart-grid">
      <section className="panel chart-panel">
        <div className="panel-heading chart-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={17} /></span><h2>Observation activity</h2></div><p>Number of satellite observations by day</p></div><span className="chart-period">Past 7 days</span></div>
        <div className="chart-statline"><strong>203</strong><span>sample observations</span><span className="chart-note-chip">Illustrative trend</span></div>
        <div className="chart-canvas"><ActivityChart /></div>
      </section>
      <section className="panel chart-panel">
        <div className="panel-heading chart-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={17} /></span><h2>FRP distribution</h2></div><p>Sample detections grouped by fire radiative power</p></div><span className="chart-period">MW</span></div>
        <div className="chart-statline"><strong>80</strong><span>sample records grouped</span><span className="chart-note-chip">Not a severity score</span></div>
        <div className="chart-canvas"><FrpChart /></div>
      </section>
    </div>
  );
}

function AlertCard({ item, active, onSelect, onPlan }: { item: AlertItem; active: boolean; onSelect: () => void; onPlan: () => void }) {
  return (
    <article className={"alert-card " + (active ? "alert-card-active" : "")}>
      <button className="alert-main" onClick={onSelect} aria-label={"Focus map on " + item.region + " alert"}>
        <div className="alert-priority-row"><PriorityBadge level={item.priority} /><span className="alert-id">{item.id}</span></div>
        <div className="alert-place">{item.region}<span>{item.municipality}</span></div>
        <p className="alert-reason">{item.reason}</p>
        <div className="alert-meta"><span><CircleDot size={12} />{item.count} observations</span><span><Clock3 size={12} />{item.latest}</span></div>
      </button>
      <div className="alert-actions"><span className="cluster-link"><Layers2 size={12} />{item.cluster}</span><button onClick={onPlan} className="alert-plan">Assess mission <ChevronRight size={13} /></button></div>
    </article>
  );
}

function DetectionsTable({ rows, onSelect, compact = false }: { rows: Detection[]; onSelect: (item: Detection) => void; compact?: boolean }) {
  return (
    <div className="table-scroll">
      <table className="detection-table">
        <thead><tr><th>Observation</th><th>Location</th><th>Input source</th><th>Confidence</th><th>FRP</th><th>Replay time</th><th>Priority</th>{!compact && <th />}</tr></thead>
        <tbody>{rows.map((item) => (
          <tr key={item.id} onClick={() => onSelect(item)}>
            <td><span className="id-cell"><span className="table-observation-dot" style={{ background: priorityColors[item.priority] }} />{item.id}</span></td>
            <td>{item.region}</td><td><span className="satellite-cell"><Satellite size={13} />{item.satellite}</span></td><td><span className="confidence-cell"><span className={"confidence-dot confidence-" + item.confidence.toLowerCase()} />{item.confidence}</span></td><td className="mono-cell">{item.frp.toFixed(1)} <span>MW</span></td><td className="mono-cell muted-cell">{item.acquired}</td><td><PriorityBadge level={item.priority} /></td>{!compact && <td><button className="table-action" aria-label={"View " + item.id}><ArrowUpRight size={15} /></button></td>}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function MissionModal({ onClose, onCreate, initialTarget }: { onClose: () => void; onCreate: (mission: Mission) => void; initialTarget?: string }) {
  const [name, setName] = useState("");
  const [target, setTarget] = useState(initialTarget || "Tizi Ouzou · CL-028");
  const [asset, setAsset] = useState("Atlas-Recon-X1");
  const [objective, setObjective] = useState("Visual perimeter check");
  const [planned, setPlanned] = useState("Today, 15:00");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onCreate({ id: "MSN-" + String(15 + Math.floor(Math.random() * 84)).padStart(3, "0"), name: name.trim() || "Priority area reconnaissance", target, asset, planned, status: "Pending", objective });
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="mission-modal" role="dialog" aria-modal="true" aria-labelledby="mission-modal-title">
        <div className="modal-header"><div><span className="section-eyebrow">OPERATIONS · SIMULATED</span><h2 id="mission-modal-title">Create reconnaissance mission</h2><p>Plan a follow-up for an area that needs closer review.</p></div><button className="icon-button" onClick={onClose} aria-label="Close dialog"><X size={18} /></button></div>
        <form onSubmit={submit} className="mission-form">
          <label>Mission name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Eastern ridge check" /></label>
          <div className="form-row"><label>Target candidate<select value={target} onChange={(e) => setTarget(e.target.value)}>{clusterData.map((cluster) => <option key={cluster.id}>{cluster.region} · {cluster.id}</option>)}</select></label><label>Simulation profile<select value={asset} onChange={(e) => setAsset(e.target.value)}><option>Atlas-Recon-X1</option><option>Unassigned</option></select></label></div>
          <div className="form-row"><label>Objective<select value={objective} onChange={(e) => setObjective(e.target.value)}><option>Visual perimeter check</option><option>Assess access and smoke direction</option><option>Confirm repeat observations</option></select></label><label>Planned time<input value={planned} onChange={(e) => setPlanned(e.target.value)} /></label></div>
          <div className="sim-notice"><Plane size={16} /><span><strong>Planning record only</strong> Feasibility assessment is required before simulated route generation. This does not dispatch or control an aircraft.</span></div>
          <div className="modal-footer"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button type="submit" className="primary-button"><Plus size={16} />Add planning record</button></div>
        </form>
      </section>
    </div>
  );
}

function Sidebar({ active, onChange, mobileOpen, onClose }: { active: Page; onChange: (page: Page) => void; mobileOpen: boolean; onClose: () => void }) {
  return (
    <>
      {mobileOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={onClose} />}
      <aside className={"sidebar " + (mobileOpen ? "sidebar-open" : "")}>
        <div className="brand-wrap"><img className="brand-logo" src="/assets/vigifeu-logo-lockup.png" alt="VIGIFEU DZ — Detect, Alert, Protect" /><button className="mobile-close" onClick={onClose} aria-label="Close menu"><X size={17} /></button></div>
        <div className="workspace-selector"><span className="workspace-mark">DZ</span><span><b>Algeria EOC</b><small>National coordination</small></span><ChevronDown size={14} /></div>
        <nav className="main-nav" aria-label="Main navigation">
          {navGroups.map((group) => <div className="nav-group" key={group.title}><div className="nav-group-title">{group.title}</div>{group.items.map(({ id, label, icon: Icon }) => <button key={id} className={"nav-item " + (active === id ? "nav-item-active" : "")} onClick={() => { onChange(id); onClose(); }}><Icon size={17} strokeWidth={1.8} /><span>{label}</span>{id === "priorities" && <span className="nav-count">04</span>}</button>)}</div>)}
        </nav>
        <div className="sidebar-bottom"><div className="system-status"><span className="status-indicator" /><span><b>Scenario replay</b><small>External data not connected</small></span><MoreHorizontal size={17} /></div><div className="sidebar-footer"><span>VIGIFEU DZ · EOC</span><span>v0.1</span></div></div>
      </aside>
    </>
  );
}

function HeaderBar({ page, onMenu, onNewMission }: { page: Page; onMenu: () => void; onNewMission: () => void }) {
  return (
    <header className="topbar">
      <div className="topbar-left"><button className="mobile-menu" onClick={onMenu} aria-label="Open navigation"><Menu size={19} /></button><div className="breadcrumb"><span>VIGIFEU DZ</span><ChevronRight size={13} /><b>{pageLabels[page]}</b></div></div>
      <div className="topbar-controls"><div className="data-freshness"><span className="freshness-dot" /><span><b>Scenario replay</b><small>Static demo · not live</small></span></div><div className="topbar-divider" /><button className="scope-select"><MapPin size={14} /><span>Algeria</span><ChevronDown size={14} /></button><button className="top-icon-button notification-button" aria-label="Notifications"><Bell size={17} /><i /></button><div className="user-chip"><span><b>Unified EOC</b><small>Operations desk</small></span><ChevronDown size={13} /></div><button className="top-new-mission" onClick={onNewMission}><Plus size={15} />Mission planner</button></div>
    </header>
  );
}

function PageHeading({ eyebrow, title, description, right }: { eyebrow: string; title: string; description: string; right?: ReactNode }) {
  return <div className="page-heading"><div><div className="section-eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{right && <div className="heading-actions">{right}</div>}</div>;
}

function OverviewPage({ focus, selectedDetection, selectedAlert, onDetectionSelect, onAlertSelect, onPageChange }: {
  focus: Coordinate | null; selectedDetection: string | null; selectedAlert: string | null;
  onDetectionSelect: (item: Detection) => void; onAlertSelect: (item: AlertItem) => void;
  onPageChange: (page: Page) => void;
}) {
  const [showPreviewNotice, setShowPreviewNotice] = useState(true);
  return (
    <div className="page-content overview-content">
      {showPreviewNotice && <div className="preview-banner"><span className="preview-banner-icon"><Activity size={15} /></span><span><b>Design preview</b><i />Illustrative values and map points · No live satellite feed connected</span><button onClick={() => setShowPreviewNotice(false)} aria-label="Dismiss design preview notice"><X size={14} /></button></div>}
      <PageHeading eyebrow="Unified EOC · Algeria" title="National operations overview" description="Review candidate incidents, spread scenarios, event alerts, and UAV mission safety." right={<span className="sample-tag sample-tag-large">SCENARIO REPLAY · NOT LIVE</span>} />
      <div className="metric-grid">
        <MetricCard title="Candidate incidents" value="03" note="All require operator review" icon={Satellite} />
        <MetricCard title="Event alerts" value="04" note="Illustrative event history" icon={Layers2} />
        <MetricCard title="Zone intersections" value="01" note="Scenario geofence only" icon={ShieldAlert} />
        <MetricCard title="Candidate depots" value="02" note="Status unverified · simulation" icon={Plane} />
      </div>
      <div className="primary-grid">
        <section className="panel map-panel">
          <div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>National situation map</h2></div><p>Algeria <span className="title-separator">·</span> Illustrative scenario locations</p></div><button className="panel-action" onClick={() => onPageChange("map")}>Open map <ArrowUpRight size={14} /></button></div>
          <MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} />
          <div className="map-footer"><span><span className="legend-symbol legend-detection" />Candidate event</span><span><span className="legend-symbol legend-cluster" />Illustrative cluster</span><span><span className="legend-symbol legend-priority" />Scenario area</span><span className="map-footer-right"><Database size={12} />Organizer / external feeds disconnected</span></div>
        </section>
        <section className="panel alerts-panel">
          <div className="panel-heading alerts-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><AlertTriangle size={16} /></span><h2>Priority alerts</h2><span className="alert-total">04</span></div><p>Areas suggested for operator review</p></div><button className="icon-button subtle-button" aria-label="More alert options"><MoreHorizontal size={18} /></button></div>
          <div className="alert-list">{alerts.map((item) => <AlertCard key={item.id} item={item} active={selectedAlert === item.id} onSelect={() => onAlertSelect(item)} onPlan={() => onPageChange("missions")} />)}</div>
          <button className="text-link alert-list-link" onClick={() => onPageChange("priorities")}>Review alert history <ArrowUpRight size={14} /></button>
        </section>
      </div>
      <ChartRow />
      <div className="secondary-grid">
        <section className="panel detections-panel">
          <div className="panel-heading table-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Satellite size={16} /></span><h2>Recent observations</h2><span className="table-count">08 sample rows</span></div><p>Illustrative hotspot measurements · selected replay</p></div><button className="text-link" onClick={() => onPageChange("detections")}>All detections <ArrowUpRight size={14} /></button></div>
          <DetectionsTable rows={detections.slice(0, 5)} onSelect={onDetectionSelect} compact />
        </section>
        <section className="panel mission-preview-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Plane size={16} /></span><h2>Reconnaissance</h2></div><p>Operational follow-up · simulated</p></div><button className="text-link" onClick={() => onPageChange("missions")}>View missions <ArrowUpRight size={14} /></button></div>
          <div className="mission-preview-card"><div className="mission-preview-top"><span className="mission-state-dot" /><span className="mission-status">SIMULATED · IN PROGRESS</span><span className="mission-id">DEMO-MSN-014</span></div><h3>Eastern ridge reconnaissance</h3><div className="mission-target"><MapPin size={13} />Tizi Ouzou <span>·</span> CL-028</div><div className="mission-progress"><span style={{ width: "58%" }} /></div><div className="mission-preview-bottom"><span><Plane size={13} />Atlas-Recon-X1</span><span>58% simulated</span></div></div>
          <button className="mission-create-inline" onClick={() => onPageChange("missions")}><Plus size={15} />Open mission workflow</button>
        </section>
      </div>
      <div className="data-footnote"><AlertTriangle size={13} /><span>All values shown are illustrative UI sample data. Satellite observations indicate possible hotspots; they do not confirm a fire.</span></div>
    </div>
  );
}

function LiveMapPage({ focus, selectedDetection, onDetectionSelect }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void }) {
  const [region, setRegion] = useState("Northern Algeria");
  return (
    <div className="page-content subpage-content">
      <PageHeading eyebrow="COMMAND · GEOSPATIAL VIEW" title="National map" description="Explore illustrative candidate locations with geographic context." right={<span className="sample-tag sample-tag-large">SCENARIO DATA · NOT LIVE</span>} />
      <div className="filter-bar"><label className="search-control"><Search size={15} /><input placeholder="Search region or observation ID" /></label><select value={region} onChange={(e) => setRegion(e.target.value)}><option>Northern Algeria</option><option>All Algeria</option><option>Tell Atlas</option></select><button className="filter-pill"><Clock3 size={14} />Sample period <ChevronDown size={13} /></button><button className="filter-pill"><SlidersHorizontal size={14} />Confidence <ChevronDown size={13} /></button><button className="export-button"><Layers2 size={14} />Layers</button></div>
      <div className="full-map-layout"><section className="panel map-panel full-map-card"><div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Map size={16} /></span><h2>{region}</h2><span className="sample-tag">8 DISPLAYED</span></div><p>Click an observation to inspect its satellite measurements</p></div><button className="icon-button subtle-button" aria-label="More map options"><MoreHorizontal size={18} /></button></div><MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} full /><div className="map-footer"><span><span className="legend-symbol legend-detection" />Observation</span><span><span className="legend-symbol legend-cluster" />Cluster extent</span><span><span className="legend-symbol legend-priority" />Priority area</span><span className="map-footer-right"><Navigation size={12} />Map attribution shown on map</span></div></section>
        <aside className="panel map-details-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Crosshair size={16} /></span><h2>Selected observation</h2></div><p>{selectedDetection || "Select a map marker"}</p></div></div>{selectedDetection ? <DetectionDetail item={detections.find((d) => d.id === selectedDetection) || detections[0]} /> : <div className="empty-detail"><span className="empty-detail-icon"><MapPin size={20} /></span><b>Choose a point on the map</b><p>Observation details will appear here while the map stays in view.</p></div>}<div className="map-detail-separator" /><div className="layer-summary"><div className="section-eyebrow">VISIBLE LAYERS</div><div><span className="layer-dot layer-orange" />Satellite observations <b>08</b></div><div><span className="layer-dot layer-cyan" />Related clusters <b>04</b></div><div><span className="layer-dot layer-red" />Priority zones <b>06</b></div></div></aside></div>
    </div>
  );
}

function DetectionDetail({ item }: { item: Detection }) {
  return <div className="detection-detail"><div className="detail-region"><span className="detail-pulse" /><div><b>{item.region}</b><small>{item.id}</small></div><PriorityBadge level={item.priority} /></div><div className="detail-coordinate"><MapPin size={13} />{item.coordinate[0].toFixed(3)}° N, {item.coordinate[1].toFixed(3)}° E</div><div className="detail-measurements"><div><span>FRP</span><b>{item.frp.toFixed(1)} <small>MW</small></b></div><div><span>Bright TI4</span><b>{item.brightness.toFixed(1)} <small>K</small></b></div><div><span>Confidence</span><b>{item.confidence}</b></div><div><span>Input source</span><b>{item.satellite}</b></div></div><div className="detail-time"><Clock3 size={13} />Replay time {item.acquired}<span>Illustrative</span></div><div className="detail-disclaimer">Illustrative observation for investigation. This record is not a confirmed incident.</div></div>;
}

function DetectionsPage({ onSelect }: { onSelect: (item: Detection) => void }) {
  const [query, setQuery] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("All priorities");
  const visible = useMemo(() => detections.filter((item) => {
    const matchQuery = (item.id + " " + item.region + " " + item.satellite).toLowerCase().includes(query.toLowerCase());
    return matchQuery && (priorityFilter === "All priorities" || item.priority === priorityFilter);
  }), [query, priorityFilter]);
  return <div className="page-content subpage-content"><PageHeading eyebrow="INTELLIGENCE · OBSERVATION INPUTS" title="Scenario observations" description="Inspect illustrative measurements separately from candidate incident analysis." right={<span className="sample-tag sample-tag-large">SYNTHETIC DEMO</span>} /><div className="panel detections-full-panel"><div className="table-toolbar"><label className="search-control"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by ID, location, scenario source" /></label><select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}><option>All priorities</option><option>Critical</option><option>High</option><option>Medium</option><option>Low</option></select><button className="filter-pill"><Filter size={14} />More filters</button><span className="table-result-count">{visible.length} of {detections.length} scenario records</span></div><DetectionsTable rows={visible} onSelect={onSelect} /><div className="table-bottom-note"><Database size={13} />Organizer observations and external satellite feeds are not connected. These values are illustrative only.</div></div></div>;
}

function ClustersPage({ focus, onSelectCluster, selectedCluster }: { focus: Coordinate | null; onSelectCluster: (cluster: typeof clusterData[number]) => void; selectedCluster: string }) {
  const active = clusterData.find((item) => item.id === selectedCluster) || clusterData[0];
  const scores = active.id === "CL-028" ? [72, 38, 12, 19] : active.id === "CL-024" ? [64, 43, 10, 34] : [49, 46, 14, 41];
  const hypotheses = [
    { name: "Potential wildfire", evidence: "Persistence + nearby thermal observations" },
    { name: "Agricultural burn", evidence: "Land use / permit context unavailable" },
    { name: "Persistent industrial heat", evidence: "Facility context unavailable" },
    { name: "Isolated anomaly", evidence: "Short observation history" },
  ];
  return <div className="page-content subpage-content"><PageHeading eyebrow="P01 · FIREFINGERPRINT" title="Incident intelligence" description="Review candidate incidents, spatial grouping and four independent hypotheses." right={<span className="sample-tag sample-tag-large">ILLUSTRATIVE RULE OUTPUT</span>} /><div className="cluster-page-grid"><section className="panel cluster-list-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Layers2 size={16} /></span><h2>Candidate incidents</h2></div><p>Potential events · not confirmed fires</p></div><span className="alert-total">04</span></div><div className="cluster-list">{clusterData.map((item) => <button key={item.id} className={"cluster-list-item " + (selectedCluster === item.id ? "cluster-list-active" : "")} onClick={() => onSelectCluster(item)}><div className="cluster-list-top"><span className="cluster-id"><span className="cluster-small-dot" style={{ background: priorityColors[item.priority] }} />{item.id}</span><PriorityBadge level={item.priority} /></div><strong>{item.region}</strong><div className="cluster-list-meta"><span><CircleDot size={12} />{item.count} observations</span><span>{item.period}</span></div></button>)}</div></section><div className="cluster-detail-column"><section className="panel map-panel cluster-map-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>{active.region}</h2><span className="sample-tag">{active.id}</span></div><p>Scenario location · schematic map</p></div></div><MapPanel focus={focus || active.coordinate} selectedDetection={null} onDetectionSelect={() => {}} /></section><section className="panel cluster-stats-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Activity size={16} /></span><h2>Hypothesis assessment</h2></div><p>Four explainable signals · calibration and reference data unavailable</p></div><PriorityBadge level={active.priority} /></div><div className="cluster-stat-grid"><div><span>Observations</span><b>{active.count} <small>sample</small></b></div><div><span>Extent</span><b>{active.extent} <small>demo</small></b></div><div><span>Observation window</span><b>{active.period}</b></div><div><span>Mean FRP</span><b>{active.avgFrp} <small>MW · sample</small></b></div></div><div className="hypothesis-list">{hypotheses.map((item, i) => <div className="hypothesis-row" key={item.name}><div className="hypothesis-label"><b>{item.name}</b><small>{item.evidence}</small></div><div className="hypothesis-track"><i style={{ width: scores[i] + "%" }} /></div><strong>{scores[i]}<small>/100</small></strong></div>)}</div><div className="cluster-explainer"><AlertTriangle size={14} /><span>Rule scores are a reproducible demo only, not calibrated probabilities. Missing context is unknown, not evidence of no fire.</span></div></section></div></div></div>;
}

function PrioritiesPage({ onAlertSelect, selectedAlert }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void; onAlertSelect: (item: AlertItem) => void; selectedAlert: string | null }) {
  const triggers = ["ESCALATION", "THREAT", "NEW", "EXPANSION"];
  return <div className="page-content subpage-content"><PageHeading eyebrow="P03 · ALERT BRAIN" title="Event alert history" description="Review deduplicated NEW, ESCALATION, EXPANSION, THREAT and URGENT triggers with evidence and prior state." right={<span className="sample-tag sample-tag-large">SCENARIO HISTORY</span>} /><div className="priority-summary-grid"><article className="priority-summary-card"><span className="summary-level summary-high">Escalation</span><b>01</b><small>Persistence changed</small></article><article className="priority-summary-card"><span className="summary-level summary-critical">Threat</span><b>01</b><small>Geofence intersection</small></article><article className="priority-summary-card"><span className="summary-level summary-medium">New</span><b>01</b><small>Candidate added</small></article><article className="priority-summary-card"><span className="summary-level summary-low">Urgent</span><b>—</b><small>ETI undetermined</small></article></div><div className="priority-page-grid"><section className="panel event-history-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Bell size={16} /></span><h2>Incident state timeline</h2></div><p>Identical unchanged state is suppressed; material changes remain in history.</p></div><span className="sample-tag">4 EVENTS</span></div>{alerts.map((item, index) => <article key={item.id} className="event-history-row"><div className="event-history-time"><span>{item.latest}</span><i /></div><div className="event-history-content"><div><PriorityBadge level={item.priority} /><span className="event-trigger">{triggers[index]}</span><span className="event-ref">{item.id} · {item.cluster}</span></div><h3>{item.region} <small>{item.municipality}</small></h3><p>{item.reason}</p><div className="event-state"><span>{index === 0 ? "Monitoring" : index === 1 ? "No intersection" : index === 2 ? "—" : "Previous area"}</span><ChevronRight size={13} /><b>{index === 0 ? "Persistent" : index === 1 ? "Threatened zone" : index === 2 ? "New candidate" : "Expanded area"}</b></div><button className="text-link" onClick={() => onAlertSelect(item)}>Focus this event <ArrowUpRight size={13} /></button></div></article>)}<div className="eti-unavailable"><AlertTriangle size={15} /><span><b>URGENT not generated.</b> Estimated time of impact is undetermined because validated forecast inputs are unavailable.</span></div></section><section className="panel bulletin-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><ShieldCheck size={16} /></span><h2>Authority review</h2></div><p>Draft output · not distributed</p></div><span className="draft-state">DRAFT</span></div><div className="authority-steps"><span>Candidate assessed</span><i /><b>Institutional review required</b><i /><span>Authority approval</span><i /><span>Existing public channels</span></div><div className="bulletin-preview"><small>SAMPLE BULLETIN · INTERNAL REVIEW</small><h3>Potential wildfire activity near {alerts[0].region}</h3><p>Illustrative scenario information requires location, source, time and affected area validation by the competent authority before publication.</p><div><AlertTriangle size={14} />No direct citizen, SMS or broadcast integration.</div></div><p className="method-note"><ShieldAlert size={14} />The platform prepares decision support. It does not issue evacuation orders or contact the public.</p></section></div></div>;
}

function SpreadPage({ focus, selectedDetection, onDetectionSelect }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void }) {
  const [horizon, setHorizon] = useState(3);
  const active = detections.find((item) => item.id === selectedDetection) || detections[0];
  const point = mapPositions[active.region] || { x: 58, y: 47 };
  const scenarios: Record<number, { area: string; exposed: string }> = { 1: { area: "2.4", exposed: "No intersection" }, 3: { area: "5.7", exposed: "1 illustrative zone" }, 6: { area: "9.1", exposed: "2 illustrative zones" } };
  return <div className="page-content subpage-content"><PageHeading eyebrow="P02 · FIREFUTURE" title="Fire spread scenarios" description="Compare 1, 3 and 6 hour directional scenarios with their inputs and uncertainty." right={<span className="sample-tag sample-tag-large">SIMULATED INPUTS</span>} />
    <div className="scenario-banner"><Wind size={16} /><b>Wind assumption</b><span>NW · 24 km/h · scenario only</span><i />Terrain, land cover and validated geofences are unavailable.</div>
    <div className="horizon-switch">{[1, 3, 6].map((hours) => <button key={hours} className={horizon === hours ? "horizon-active" : ""} onClick={() => setHorizon(hours)}>{hours} hour{hours > 1 ? "s" : ""}<small>scenario</small></button>)}</div>
    <div className="forecast-layout"><section className="panel forecast-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Navigation size={16} /></span><h2>Directional scenario area</h2></div><p>{active.region} · illustrative projection · not a fire perimeter</p></div><span className="sample-tag">T+{horizon}H</span></div><div className="spread-map-wrap"><MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} /><span className={"spread-ring spread-ring-" + horizon} style={{ left: point.x + "%", top: point.y + "%" }}><b>{horizon}h</b></span></div><div className="map-footer"><span><span className="legend-symbol legend-detection" />Candidate location</span><span><span className="legend-symbol legend-priority" />Scenario area</span><span className="map-footer-right">Schematic geography · verify before use</span></div></section>
      <aside className="forecast-side"><section className="panel forecast-result"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={16} /></span><h2>Scenario output</h2></div><p>Derived demonstration values</p></div></div><div className="forecast-area"><strong>{scenarios[horizon].area}</strong><span>km²</span><small>Illustrative spread area</small></div><div className="forecast-stat"><span>Protected-zone intersection</span><b>{scenarios[horizon].exposed}</b></div><div className="forecast-stat"><span>Estimated time of impact</span><b className="unknown-state">Undetermined</b></div><div className="forecast-stat"><span>Scenario uncertainty</span><b>High · inputs incomplete</b></div></section><section className="panel forecast-inputs"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Database size={16} /></span><h2>Input status</h2></div></div></div><div className="input-status-row"><span>Wind</span><b>Simulated · 24 km/h NW</b></div><div className="input-status-row"><span>Terrain / land cover</span><b>Unavailable</b></div><div className="input-status-row"><span>Geofence layer</span><b>Illustrative only</b></div><div className="input-status-row"><span>Data freshness</span><b>Replay timeline</b></div><div className="forecast-caution"><AlertTriangle size={14} />ETI stays undetermined when inputs are insufficient. Direction and reach are not guaranteed.</div></section></aside></div>
  </div>;
}

function MissionFeasibility() {
  const [crosswindLimit, setCrosswindLimit] = useState(30);
  const target: Coordinate = [36.712, 4.052];
  const rows = [
    { id: "DEPOT-TIZI", name: "Tizi candidate", coord: [36.7118, 4.0459] as Coordinate },
    { id: "DEPOT-TARF", name: "El Tarf candidate", coord: [36.7672, 8.3138] as Coordinate },
  ].map((depot) => {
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
function MissionsPage({ missions, onPlan }: { missions: Mission[]; onPlan: () => void }) {
  const [tab, setTab] = useState<"P04" | "P05" | "P06">("P04");
  return <div className="page-content subpage-content"><PageHeading eyebrow="OPERATIONS · SIMULATION ONLY" title="UAV mission workflow" description="Feasibility gates coverage planning and simulated flight adaptation." right={<span className="sample-tag sample-tag-large">NOT A FLIGHT AUTHORIZATION</span>} /><div className="module-tabs">{[{ id: "P04" as const, title: "Feasibility", detail: "Drone Guardian" }, { id: "P05" as const, title: "Coverage route", detail: "SmartSweep" }, { id: "P06" as const, title: "Adaptation", detail: "Mission Autopilot" }].map((item) => <button key={item.id} className={tab === item.id ? "module-tab module-tab-active" : "module-tab"} onClick={() => setTab(item.id)}><small>{item.id}</small><b>{item.title}</b><span>{item.detail}</span></button>)}</div>{tab === "P04" && <MissionFeasibility />}{tab === "P05" && <MissionCoverage />}{tab === "P06" && <MissionAutopilot />}<section className="panel mission-history"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Plane size={16} /></span><h2>Local mission queue</h2><span className="sample-tag">{missions.length} DEMO RECORDS</span></div><p>Scenario records only · no UAV dispatch or hardware control</p></div><button className="text-link" onClick={onPlan}>Add planning note <ArrowUpRight size={14} /></button></div><div className="missions-table-wrap"><table className="missions-table"><thead><tr><th>Scenario mission</th><th>Target</th><th>Profile</th><th>Objective</th><th>State</th></tr></thead><tbody>{missions.map((mission) => <tr key={mission.id}><td>{mission.name}<small>{mission.id}</small></td><td>{mission.target}</td><td>Atlas-Recon-X1</td><td>{mission.objective}</td><td>SIMULATED · {mission.status.toUpperCase()}</td></tr>)}</tbody></table></div></section></div>;
}

export default function App() {
  const [activePage, setActivePage] = useState<Page>("overview");
  const [selectedDetection, setSelectedDetection] = useState<string | null>(null);
  const [focus, setFocus] = useState<Coordinate | null>(null);
  const [selectedAlert, setSelectedAlert] = useState<string | null>(null);
  const [selectedCluster, setSelectedCluster] = useState("CL-028");
  const [missions, setMissions] = useState(initialMissions);
  const [missionModal, setMissionModal] = useState(false);
  const [missionTarget, setMissionTarget] = useState<string | undefined>();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [toast, setToast] = useState("");

  function selectDetection(item: Detection) {
    setSelectedDetection(item.id);
    setFocus(item.coordinate);
    setSelectedAlert(null);
  }

  function selectAlert(item: AlertItem) {
    setSelectedAlert(item.id);
    setFocus(item.coordinate);
    setSelectedDetection(null);
  }

  function openMission(target?: string) {
    setMissionTarget(target);
    setMissionModal(true);
  }

  function createMission(item: Mission) {
    setMissions((current) => [item, ...current]);
    setMissionModal(false);
    setActivePage("missions");
    setToast("Mission added to the local sample queue");
    window.setTimeout(() => setToast(""), 3600);
  }

  function selectCluster(item: typeof clusterData[number]) {
    setSelectedCluster(item.id);
    setFocus(item.coordinate);
    setSelectedDetection(null);
  }

  return (
    <div className="app-shell">
      <Sidebar active={activePage} onChange={setActivePage} mobileOpen={mobileOpen} onClose={() => setMobileOpen(false)} />
      <div className="main-column">
        <HeaderBar page={activePage} onMenu={() => setMobileOpen(true)} onNewMission={() => setActivePage("missions")} />
        <main>
          {activePage === "overview" && <OverviewPage focus={focus} selectedDetection={selectedDetection} selectedAlert={selectedAlert} onDetectionSelect={selectDetection} onAlertSelect={selectAlert} onPageChange={setActivePage} />}
          {activePage === "map" && <LiveMapPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} />}
          {activePage === "detections" && <DetectionsPage onSelect={(item) => { selectDetection(item); setActivePage("map"); }} />}
          {activePage === "clusters" && <ClustersPage focus={focus} onSelectCluster={selectCluster} selectedCluster={selectedCluster} />}
          {activePage === "spread" && <SpreadPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} />}
          {activePage === "priorities" && <PrioritiesPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} onAlertSelect={selectAlert} selectedAlert={selectedAlert} />}
          {activePage === "missions" && <MissionsPage missions={missions} onPlan={() => openMission()} />}
        </main>
      </div>
      {missionModal && <MissionModal onClose={() => setMissionModal(false)} onCreate={createMission} initialTarget={missionTarget} />}
      {toast && <div className="toast-message"><span><Check size={15} /></span>{toast}</div>}
    </div>
  );
}
