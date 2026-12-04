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
  Plus,
  Search,
  Satellite,
  ShieldAlert,
  SlidersHorizontal,
  Target,
  X,
} from "lucide-react";
import "./app.css";

type Coordinate = [number, number];
type Page = "overview" | "map" | "detections" | "clusters" | "priorities" | "missions";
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
  { id: "VJ1-AL-04281", region: "Tizi Ouzou", coordinate: [36.712, 4.052], satellite: "NOAA-20", frp: 18.4, confidence: "High", brightness: 336.8, acquired: "09:42 UTC", priority: "High" },
  { id: "VJ2-AL-04276", region: "Bejaia", coordinate: [36.748, 5.064], satellite: "NOAA-21", frp: 12.1, confidence: "Nominal", brightness: 329.1, acquired: "09:38 UTC", priority: "Medium" },
  { id: "VJ1-AL-04269", region: "Bouira", coordinate: [36.375, 3.902], satellite: "NOAA-20", frp: 27.6, confidence: "High", brightness: 342.7, acquired: "09:31 UTC", priority: "Critical" },
  { id: "VJ2-AL-04251", region: "Jijel", coordinate: [36.811, 5.768], satellite: "NOAA-21", frp: 8.6, confidence: "Nominal", brightness: 321.4, acquired: "09:21 UTC", priority: "Medium" },
  { id: "VJ1-AL-04239", region: "Batna", coordinate: [35.554, 6.168], satellite: "NOAA-20", frp: 31.8, confidence: "High", brightness: 348.2, acquired: "09:08 UTC", priority: "High" },
  { id: "VJ2-AL-04224", region: "Tizi Ouzou", coordinate: [36.684, 4.119], satellite: "NOAA-21", frp: 14.2, confidence: "Nominal", brightness: 331.6, acquired: "08:54 UTC", priority: "High" },
  { id: "VJ1-AL-04211", region: "Medea", coordinate: [36.268, 2.754], satellite: "NOAA-20", frp: 6.9, confidence: "Low", brightness: 316.3, acquired: "08:32 UTC", priority: "Low" },
  { id: "VJ2-AL-04197", region: "Skikda", coordinate: [36.872, 6.901], satellite: "NOAA-21", frp: 16.7, confidence: "High", brightness: 334.5, acquired: "08:16 UTC", priority: "Medium" },
];

const alerts: AlertItem[] = [
  { id: "ALT-028", region: "Tizi Ouzou", municipality: "Ain El Hammam sector", coordinate: [36.712, 4.052], priority: "High", count: 11, latest: "09:42 UTC", reason: "Repeated detections across two overpasses", cluster: "CL-028" },
  { id: "ALT-024", region: "Bouira", municipality: "Tikjda forest edge", coordinate: [36.375, 3.902], priority: "Critical", count: 8, latest: "09:31 UTC", reason: "High FRP with dense nearby observations", cluster: "CL-024" },
  { id: "ALT-019", region: "Bejaia", municipality: "Akbou corridor", coordinate: [36.748, 5.064], priority: "Medium", count: 6, latest: "09:38 UTC", reason: "New group of nominal-confidence detections", cluster: "CL-019" },
];

const clusterData = [
  { id: "CL-028", region: "Tizi Ouzou", coordinate: [36.712, 4.052] as Coordinate, count: 11, extent: "4.8 km²", period: "08:12–09:42 UTC", priority: "High" as Priority, avgFrp: 16.8, density: "Dense" },
  { id: "CL-024", region: "Bouira", coordinate: [36.375, 3.902] as Coordinate, count: 8, extent: "3.1 km²", period: "07:48–09:31 UTC", priority: "Critical" as Priority, avgFrp: 24.2, density: "Very dense" },
  { id: "CL-019", region: "Bejaia", coordinate: [36.748, 5.064] as Coordinate, count: 6, extent: "2.6 km²", period: "08:54–09:38 UTC", priority: "Medium" as Priority, avgFrp: 11.4, density: "Moderate" },
  { id: "CL-014", region: "Batna", coordinate: [35.554, 6.168] as Coordinate, count: 5, extent: "2.1 km²", period: "06:50–09:08 UTC", priority: "High" as Priority, avgFrp: 22.7, density: "Moderate" },
];

const initialMissions: Mission[] = [
  { id: "MSN-014", name: "Eastern ridge reconnaissance", target: "Tizi Ouzou · CL-028", asset: "UAV-03 · Atlas", planned: "Today, 11:30", status: "In progress", objective: "Visual perimeter check" },
  { id: "MSN-013", name: "Bouira perimeter check", target: "Bouira · CL-024", asset: "UAV-01 · Aurès", planned: "Today, 12:15", status: "Approved", objective: "Assess access and smoke direction" },
  { id: "MSN-012", name: "Akbou follow-up", target: "Bejaia · CL-019", asset: "Unassigned", planned: "Today, 14:00", status: "Pending", objective: "Confirm repeat observations" },
];

const pageLabels: Record<Page, string> = {
  overview: "Overview",
  map: "Live map",
  detections: "Detections",
  clusters: "Clusters",
  priorities: "Priority analysis",
  missions: "UAV missions",
};

const navGroups: { title: string; items: { id: Page; label: string; icon: ComponentType<{ size?: number; strokeWidth?: number }> }[] }[] = [
  { title: "Workspace", items: [{ id: "overview", label: "Overview", icon: LayoutDashboard }] },
  { title: "Monitoring", items: [{ id: "map", label: "Live map", icon: Map }, { id: "detections", label: "Detections", icon: Satellite }, { id: "clusters", label: "Clusters", icon: Layers2 }] },
  { title: "Intelligence", items: [{ id: "priorities", label: "Priority analysis", icon: ShieldAlert }] },
  { title: "Operations", items: [{ id: "missions", label: "UAV missions", icon: Plane }] },
];

const priorityColors: Record<Priority, string> = {
  Critical: "#ff625f",
  High: "#ff963d",
  Medium: "#e9bf56",
  Low: "#70bba0",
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
        <img className="map-image" src="/assets/northern-algeria-map.svg" alt="Schematic map of northern Algeria and the Mediterranean coast" />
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
      <div className="map-caption"><span className="map-caption-pulse" />Schematic map · sample points</div>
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
      <div className="alert-actions"><span className="cluster-link"><Layers2 size={12} />{item.cluster}</span><button onClick={onPlan} className="alert-plan">Plan recon <ChevronRight size={13} /></button></div>
    </article>
  );
}

function DetectionsTable({ rows, onSelect, compact = false }: { rows: Detection[]; onSelect: (item: Detection) => void; compact?: boolean }) {
  return (
    <div className="table-scroll">
      <table className="detection-table">
        <thead><tr><th>Observation</th><th>Location</th><th>Satellite</th><th>Confidence</th><th>FRP</th><th>Acquired</th><th>Priority</th>{!compact && <th />}</tr></thead>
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
  const [asset, setAsset] = useState("UAV-03 · Atlas");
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
          <div className="form-row"><label>Target cluster<select value={target} onChange={(e) => setTarget(e.target.value)}>{clusterData.map((cluster) => <option key={cluster.id}>{cluster.region} · {cluster.id}</option>)}</select></label><label>Assign resource<select value={asset} onChange={(e) => setAsset(e.target.value)}><option>UAV-03 · Atlas</option><option>UAV-01 · Aurès</option><option>Unassigned</option></select></label></div>
          <div className="form-row"><label>Objective<select value={objective} onChange={(e) => setObjective(e.target.value)}><option>Visual perimeter check</option><option>Assess access and smoke direction</option><option>Confirm repeat observations</option></select></label><label>Planned time<input value={planned} onChange={(e) => setPlanned(e.target.value)} /></label></div>
          <div className="sim-notice"><Plane size={16} /><span><strong>Planning preview</strong> This creates a local sample mission. It does not dispatch or control a UAV.</span></div>
          <div className="modal-footer"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button type="submit" className="primary-button"><Plus size={16} />Create mission</button></div>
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
        <div className="brand-wrap"><img className="brand-logo" src="/assets/tafihalogo-lockup.png" alt="TAFIHA — Detect, Alert, Protect" /><button className="mobile-close" onClick={onClose} aria-label="Close menu"><X size={17} /></button></div>
        <div className="workspace-selector"><span className="workspace-mark">DZ</span><span><b>Algeria workspace</b><small>Environmental monitoring</small></span><ChevronDown size={14} /></div>
        <nav className="main-nav" aria-label="Main navigation">
          {navGroups.map((group) => <div className="nav-group" key={group.title}><div className="nav-group-title">{group.title}</div>{group.items.map(({ id, label, icon: Icon }) => <button key={id} className={"nav-item " + (active === id ? "nav-item-active" : "")} onClick={() => { onChange(id); onClose(); }}><Icon size={17} strokeWidth={1.8} /><span>{label}</span>{id === "priorities" && <span className="nav-count">06</span>}</button>)}</div>)}
        </nav>
        <div className="sidebar-bottom"><div className="system-status"><span className="status-indicator" /><span><b>Workspace ready</b><small>Local design preview</small></span><MoreHorizontal size={17} /></div><div className="sidebar-footer"><span>TAFIHA · MVP</span><span>v0.1</span></div></div>
      </aside>
    </>
  );
}

function HeaderBar({ page, onMenu, onNewMission }: { page: Page; onMenu: () => void; onNewMission: () => void }) {
  return (
    <header className="topbar">
      <div className="topbar-left"><button className="mobile-menu" onClick={onMenu} aria-label="Open navigation"><Menu size={19} /></button><div className="breadcrumb"><span>TAFIHA</span><ChevronRight size={13} /><b>{pageLabels[page]}</b></div></div>
      <div className="topbar-controls"><div className="data-freshness"><span className="freshness-dot" /><span><b>Sample snapshot</b><small>Not a live feed</small></span></div><div className="topbar-divider" /><button className="scope-select"><MapPin size={14} /><span>Algeria</span><ChevronDown size={14} /></button><button className="top-icon-button notification-button" aria-label="Notifications"><Bell size={17} /><i /></button><div className="user-chip"><span className="user-avatar">AM</span><span><b>Analyst</b><small>Operations desk</small></span><ChevronDown size={13} /></div><button className="top-new-mission" onClick={onNewMission}><Plus size={15} />New mission</button></div>
    </header>
  );
}

function PageHeading({ eyebrow, title, description, right }: { eyebrow: string; title: string; description: string; right?: ReactNode }) {
  return <div className="page-heading"><div><div className="section-eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{right && <div className="heading-actions">{right}</div>}</div>;
}

function OverviewPage({ focus, selectedDetection, selectedAlert, onDetectionSelect, onAlertSelect, onPlanMission, onPageChange }: {
  focus: Coordinate | null; selectedDetection: string | null; selectedAlert: string | null;
  onDetectionSelect: (item: Detection) => void; onAlertSelect: (item: AlertItem) => void;
  onPlanMission: (target?: string) => void; onPageChange: (page: Page) => void;
}) {
  const [showPreviewNotice, setShowPreviewNotice] = useState(true);
  return (
    <div className="page-content overview-content">
      {showPreviewNotice && <div className="preview-banner"><span className="preview-banner-icon"><Activity size={15} /></span><span><b>Design preview</b><i />Illustrative values and map points · No live satellite feed connected</span><button onClick={() => setShowPreviewNotice(false)} aria-label="Dismiss design preview notice"><X size={14} /></button></div>}
      <PageHeading eyebrow="Monitoring center · Algeria" title="Environmental overview" description="Review satellite observations, emerging clusters, and areas to investigate." right={<><button className="date-filter"><Clock3 size={14} /><span>Recent sample</span><ChevronDown size={14} /></button><button className="export-button"><SlidersHorizontal size={14} />Filters</button></>} />
      <div className="metric-grid">
        <MetricCard title="Satellite observations" value="1,284" note="Illustrative VIIRS sample" icon={Satellite} />
        <MetricCard title="Detection clusters" value="28" note="Potential groups · not confirmed fires" icon={Layers2} />
        <MetricCard title="Priority areas" value="06" note="1 critical · 2 high priority" icon={ShieldAlert} />
        <MetricCard title="UAV missions" value="03" note="1 in progress · simulated" icon={Plane} />
      </div>
      <div className="primary-grid">
        <section className="panel map-panel">
          <div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>Detection map</h2></div><p>Northern Algeria <span className="title-separator">·</span> Satellite observations and related clusters</p></div><button className="panel-action" onClick={() => onPageChange("map")}>Open map <ArrowUpRight size={14} /></button></div>
          <MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} />
          <div className="map-footer"><span><span className="legend-symbol legend-detection" />Observation</span><span><span className="legend-symbol legend-cluster" />Cluster extent</span><span><span className="legend-symbol legend-priority" />Higher investigation priority</span><span className="map-footer-right"><Database size={12} />VIIRS sample · illustrative</span></div>
        </section>
        <section className="panel alerts-panel">
          <div className="panel-heading alerts-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><AlertTriangle size={16} /></span><h2>Priority alerts</h2><span className="alert-total">03</span></div><p>Areas suggested for operator review</p></div><button className="icon-button subtle-button" aria-label="More alert options"><MoreHorizontal size={18} /></button></div>
          <div className="alert-list">{alerts.map((item) => <AlertCard key={item.id} item={item} active={selectedAlert === item.id} onSelect={() => onAlertSelect(item)} onPlan={() => onPlanMission(item.region + " · " + item.cluster)} />)}</div>
          <button className="text-link alert-list-link" onClick={() => onPageChange("priorities")}>Review priority analysis <ArrowUpRight size={14} /></button>
        </section>
      </div>
      <ChartRow />
      <div className="secondary-grid">
        <section className="panel detections-panel">
          <div className="panel-heading table-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Satellite size={16} /></span><h2>Recent observations</h2><span className="table-count">08 sample rows</span></div><p>Raw satellite measurements · selected period</p></div><button className="text-link" onClick={() => onPageChange("detections")}>All detections <ArrowUpRight size={14} /></button></div>
          <DetectionsTable rows={detections.slice(0, 5)} onSelect={onDetectionSelect} compact />
        </section>
        <section className="panel mission-preview-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Plane size={16} /></span><h2>Reconnaissance</h2></div><p>Operational follow-up · simulated</p></div><button className="text-link" onClick={() => onPageChange("missions")}>View missions <ArrowUpRight size={14} /></button></div>
          <div className="mission-preview-card"><div className="mission-preview-top"><span className="mission-state-dot" /><span className="mission-status">IN PROGRESS</span><span className="mission-id">MSN-014</span></div><h3>Eastern ridge reconnaissance</h3><div className="mission-target"><MapPin size={13} />Tizi Ouzou <span>·</span> CL-028</div><div className="mission-progress"><span style={{ width: "58%" }} /></div><div className="mission-preview-bottom"><span><Plane size={13} />UAV-03 · Atlas</span><span>58% simulated</span></div></div>
          <button className="mission-create-inline" onClick={() => onPlanMission()}><Plus size={15} />Plan a reconnaissance mission</button>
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
      <PageHeading eyebrow="MONITORING · GEOSPATIAL VIEW" title="Live map" description="Explore observations and clusters while keeping geographic context." right={<span className="sample-tag sample-tag-large">SAMPLE DATA · NOT LIVE</span>} />
      <div className="filter-bar"><label className="search-control"><Search size={15} /><input placeholder="Search region or observation ID" /></label><select value={region} onChange={(e) => setRegion(e.target.value)}><option>Northern Algeria</option><option>All Algeria</option><option>Tell Atlas</option></select><button className="filter-pill"><Clock3 size={14} />Sample period <ChevronDown size={13} /></button><button className="filter-pill"><SlidersHorizontal size={14} />Confidence <ChevronDown size={13} /></button><button className="export-button"><Layers2 size={14} />Layers</button></div>
      <div className="full-map-layout"><section className="panel map-panel full-map-card"><div className="panel-heading map-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Map size={16} /></span><h2>{region}</h2><span className="sample-tag">8 DISPLAYED</span></div><p>Click an observation to inspect its satellite measurements</p></div><button className="icon-button subtle-button" aria-label="More map options"><MoreHorizontal size={18} /></button></div><MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} full /><div className="map-footer"><span><span className="legend-symbol legend-detection" />Observation</span><span><span className="legend-symbol legend-cluster" />Cluster extent</span><span><span className="legend-symbol legend-priority" />Priority area</span><span className="map-footer-right"><Navigation size={12} />Map attribution shown on map</span></div></section>
        <aside className="panel map-details-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Crosshair size={16} /></span><h2>Selected observation</h2></div><p>{selectedDetection || "Select a map marker"}</p></div></div>{selectedDetection ? <DetectionDetail item={detections.find((d) => d.id === selectedDetection) || detections[0]} /> : <div className="empty-detail"><span className="empty-detail-icon"><MapPin size={20} /></span><b>Choose a point on the map</b><p>Observation details will appear here while the map stays in view.</p></div>}<div className="map-detail-separator" /><div className="layer-summary"><div className="section-eyebrow">VISIBLE LAYERS</div><div><span className="layer-dot layer-orange" />Satellite observations <b>08</b></div><div><span className="layer-dot layer-cyan" />Related clusters <b>04</b></div><div><span className="layer-dot layer-red" />Priority zones <b>06</b></div></div></aside></div>
    </div>
  );
}

function DetectionDetail({ item }: { item: Detection }) {
  return <div className="detection-detail"><div className="detail-region"><span className="detail-pulse" /><div><b>{item.region}</b><small>{item.id}</small></div><PriorityBadge level={item.priority} /></div><div className="detail-coordinate"><MapPin size={13} />{item.coordinate[0].toFixed(3)}° N, {item.coordinate[1].toFixed(3)}° E</div><div className="detail-measurements"><div><span>FRP</span><b>{item.frp.toFixed(1)} <small>MW</small></b></div><div><span>Bright TI4</span><b>{item.brightness.toFixed(1)} <small>K</small></b></div><div><span>Confidence</span><b>{item.confidence}</b></div><div><span>Satellite</span><b>{item.satellite}</b></div></div><div className="detail-time"><Clock3 size={13} />Acquired today at {item.acquired}<span>Sample</span></div><div className="detail-disclaimer">Satellite observation for investigation. This record is not a confirmed incident.</div></div>;
}

function DetectionsPage({ onSelect }: { onSelect: (item: Detection) => void }) {
  const [query, setQuery] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("All priorities");
  const visible = useMemo(() => detections.filter((item) => {
    const matchQuery = (item.id + " " + item.region + " " + item.satellite).toLowerCase().includes(query.toLowerCase());
    return matchQuery && (priorityFilter === "All priorities" || item.priority === priorityFilter);
  }), [query, priorityFilter]);
  return <div className="page-content subpage-content"><PageHeading eyebrow="MONITORING · RAW OBSERVATIONS" title="Detections" description="Inspect satellite measurements separately from analytical interpretation." right={<span className="sample-tag sample-tag-large">ILLUSTRATIVE SAMPLE</span>} /><div className="panel detections-full-panel"><div className="table-toolbar"><label className="search-control"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by ID, location, satellite" /></label><select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}><option>All priorities</option><option>Critical</option><option>High</option><option>Medium</option><option>Low</option></select><button className="filter-pill"><Filter size={14} />More filters</button><span className="table-result-count">{visible.length} of {detections.length} sample records</span></div><DetectionsTable rows={visible} onSelect={onSelect} /><div className="table-bottom-note"><Database size={13} />Showing sample observations only. Connect the VIIRS dataset to populate this view.</div></div></div>;
}

function ClustersPage({ focus, onSelectCluster, selectedCluster }: { focus: Coordinate | null; onSelectCluster: (cluster: typeof clusterData[number]) => void; selectedCluster: string }) {
  const active = clusterData.find((item) => item.id === selectedCluster) || clusterData[0];
  return <div className="page-content subpage-content"><PageHeading eyebrow="ANALYSIS · SPATIAL GROUPING" title="Detection clusters" description="Groups of geographically related observations for operator review." right={<span className="sample-tag sample-tag-large">DBSCAN · SAMPLE OUTPUT</span>} /><div className="cluster-page-grid"><section className="panel cluster-list-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Layers2 size={16} /></span><h2>Potential groups</h2></div><p>Clusters are not confirmed fire incidents</p></div><span className="alert-total">04</span></div><div className="cluster-list">{clusterData.map((item) => <button key={item.id} className={"cluster-list-item " + (selectedCluster === item.id ? "cluster-list-active" : "")} onClick={() => onSelectCluster(item)}><div className="cluster-list-top"><span className="cluster-id"><span className="cluster-small-dot" style={{ background: priorityColors[item.priority] }} />{item.id}</span><PriorityBadge level={item.priority} /></div><strong>{item.region}</strong><div className="cluster-list-meta"><span><CircleDot size={12} />{item.count} detections</span><span>{item.period}</span></div></button>)}</div></section><div className="cluster-detail-column"><section className="panel map-panel cluster-map-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>{active.region} cluster</h2><span className="sample-tag">{active.id}</span></div><p>Geographic context · illustrative map points</p></div></div><MapPanel focus={focus || active.coordinate} selectedDetection={null} onDetectionSelect={() => {}} /></section><section className="panel cluster-stats-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Activity size={16} /></span><h2>Cluster summary</h2></div><p>{active.id} · derived sample statistics</p></div><PriorityBadge level={active.priority} /></div><div className="cluster-stat-grid"><div><span>Observations</span><b>{active.count}</b></div><div><span>Geographic extent</span><b>{active.extent}</b></div><div><span>Observation window</span><b>{active.period}</b></div><div><span>Average FRP</span><b>{active.avgFrp} <small>MW</small></b></div><div><span>Density</span><b>{active.density}</b></div><div><span>Center</span><b>{active.coordinate[0].toFixed(3)}° N, {active.coordinate[1].toFixed(3)}° E</b></div></div><div className="cluster-explainer"><CircleDot size={14} /><span>This group summarizes related satellite observations. It does not confirm one fire or determine its severity.</span></div></section></div></div></div>;
}

function PrioritiesPage({ focus, selectedDetection, onDetectionSelect, onAlertSelect, selectedAlert }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void; onAlertSelect: (item: AlertItem) => void; selectedAlert: string | null }) {
  return <div className="page-content subpage-content"><PageHeading eyebrow="INTELLIGENCE · OPERATOR REVIEW" title="Priority analysis" description="See which areas are suggested for attention and the factors behind each assessment." right={<span className="sample-tag sample-tag-large">EXPLAINABLE SAMPLE SCORE</span>} /><div className="priority-summary-grid"><article className="priority-summary-card"><span className="summary-level summary-critical">Critical</span><b>01</b><small>Sample priority area</small></article><article className="priority-summary-card"><span className="summary-level summary-high">High</span><b>02</b><small>Sample priority areas</small></article><article className="priority-summary-card"><span className="summary-level summary-medium">Medium</span><b>03</b><small>Sample priority areas</small></article><article className="priority-summary-card"><span className="summary-level summary-low">Low</span><b>04</b><small>Sample priority areas</small></article></div><div className="priority-page-grid"><section className="panel map-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Target size={16} /></span><h2>Areas for review</h2></div><p>Priority overlays and related satellite observations</p></div></div><MapPanel focus={focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} /></section><section className="panel priority-explainer-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><SlidersHorizontal size={16} /></span><h2>Why these areas?</h2></div><p>Illustrative contributing factors</p></div></div><div className="factor-list"><div className="factor-item"><span className="factor-number">01</span><div><b>Observation concentration</b><p>More nearby detections can raise review priority.</p><div className="factor-meter"><span style={{ width: "76%" }} /></div></div><strong>High</strong></div><div className="factor-item"><span className="factor-number">02</span><div><b>Repeated observations</b><p>Recurrence across observation times adds context.</p><div className="factor-meter"><span style={{ width: "61%" }} /></div></div><strong>Medium</strong></div><div className="factor-item"><span className="factor-number">03</span><div><b>FRP and confidence</b><p>Measurements inform review; they are not fire severity.</p><div className="factor-meter"><span style={{ width: "68%" }} /></div></div><strong>Medium</strong></div></div><div className="priority-alerts-mini"><div className="section-eyebrow">PRIORITY AREAS</div>{alerts.map((item) => <button key={item.id} onClick={() => onAlertSelect(item)} className="priority-mini-row"><span className="priority-mini-dot" style={{ background: priorityColors[item.priority] }} /><span><b>{item.region}</b><small>{item.count} observations · {item.latest}</small></span><PriorityBadge level={item.priority} />{selectedAlert === item.id && <Check size={14} className="selected-check" />}</button>)}</div><p className="method-note"><AlertTriangle size={13} />Sample score only. Use “investigation priority” until the method is defined and validated against suitable reference data.</p></section></div></div>;
}

function MissionsPage({ missions, onPlan }: { missions: Mission[]; onPlan: () => void }) {
  return <div className="page-content subpage-content"><PageHeading eyebrow="OPERATIONS · SIMULATED RECONNAISSANCE" title="UAV missions" description="Plan and track closer inspection of selected clusters and priority areas." right={<button className="primary-button" onClick={onPlan}><Plus size={15} />Create mission</button>} /><div className="mission-summary-grid"><div><span>Total missions</span><b>{String(missions.length).padStart(2, "0")}</b></div><div><span>Pending approval</span><b>{String(missions.filter((m) => m.status === "Pending").length).padStart(2, "0")}</b></div><div><span>In progress</span><b>{String(missions.filter((m) => m.status === "In progress").length).padStart(2, "0")}</b></div><div><span>Completed</span><b>{String(missions.filter((m) => m.status === "Completed").length).padStart(2, "0")}</b></div></div><section className="panel missions-list-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon violet-icon"><Plane size={16} /></span><h2>Mission queue</h2></div><p>Status and reconnaissance planning details</p></div><button className="filter-pill"><Filter size={14} />All statuses <ChevronDown size={13} /></button></div><div className="missions-table-wrap"><table className="missions-table"><thead><tr><th>MISSION</th><th>TARGET AREA</th><th>RESOURCE</th><th>PLANNED TIME</th><th>OBJECTIVE</th><th>STATUS</th></tr></thead><tbody>{missions.map((mission) => <tr key={mission.id}><td><span className="mission-table-name"><span className="mission-table-icon"><Plane size={14} /></span><span><b>{mission.name}</b><small>{mission.id}</small></span></span></td><td>{mission.target}</td><td>{mission.asset}</td><td>{mission.planned}</td><td>{mission.objective}</td><td><span className={"mission-state state-" + mission.status.toLowerCase().replace(" ", "-")}><span />{mission.status}</span></td></tr>)}</tbody></table></div><div className="sim-notice missions-notice"><Plane size={16} /><span><strong>Simulation only</strong> Mission statuses and telemetry are local design-preview data. This interface does not connect to or control UAV hardware.</span></div></section></div>;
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
        <HeaderBar page={activePage} onMenu={() => setMobileOpen(true)} onNewMission={() => openMission()} />
        <main>
          {activePage === "overview" && <OverviewPage focus={focus} selectedDetection={selectedDetection} selectedAlert={selectedAlert} onDetectionSelect={selectDetection} onAlertSelect={selectAlert} onPlanMission={openMission} onPageChange={setActivePage} />}
          {activePage === "map" && <LiveMapPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} />}
          {activePage === "detections" && <DetectionsPage onSelect={(item) => { selectDetection(item); setActivePage("map"); }} />}
          {activePage === "clusters" && <ClustersPage focus={focus} onSelectCluster={selectCluster} selectedCluster={selectedCluster} />}
          {activePage === "priorities" && <PrioritiesPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} onAlertSelect={selectAlert} selectedAlert={selectedAlert} />}
          {activePage === "missions" && <MissionsPage missions={missions} onPlan={() => openMission()} />}
        </main>
      </div>
      {missionModal && <MissionModal onClose={() => setMissionModal(false)} onCreate={createMission} initialTarget={missionTarget} />}
      {toast && <div className="toast-message"><span><Check size={15} /></span>{toast}</div>}
    </div>
  );
}
