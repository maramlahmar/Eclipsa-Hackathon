import { useEffect, useMemo, useState } from "react";
import { Database, Filter, Search } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { DetectionsTable } from "../../components/incidents/DetectionsTable";
import { detections as fallbackDetections } from "../incidents/scenarioData";
import { api } from "../../services/api";
import type { Detection, Priority } from "../../types";

function toPriority(conf?: string | null, frp?: number | null): Priority {
  const c = (conf || "").toLowerCase();
  if (c.includes("high") || (frp ?? 0) >= 30) return "High";
  if (c.includes("nominal") || c.includes("medium") || (frp ?? 0) >= 10) return "Medium";
  if (c.includes("low")) return "Low";
  return "Medium";
}

export function DetectionsPage({ onSelect }: { onSelect: (item: Detection) => void }) {
  const [query, setQuery] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("All priorities");
  const [rows, setRows] = useState<Detection[]>(fallbackDetections);
  const [source, setSource] = useState("demo");

  useEffect(() => {
    api.firms(200).then((res) => {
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
      if (items.length) { setRows(items); setSource("processed_firms"); }
    }).catch(() => {/* keep fallback */});
  }, []);

  const visible = useMemo(() => rows.filter((item) => {
    const matchQuery = (item.id + " " + item.region + " " + item.satellite).toLowerCase().includes(query.toLowerCase());
    return matchQuery && (priorityFilter === "All priorities" || item.priority === priorityFilter);
  }), [query, priorityFilter, rows]);

  return <div className="page-content subpage-content"><PageHeading eyebrow="INTELLIGENCE — OBSERVATION INPUTS" title="Scenario observations" description="Inspect processed FIRMS measurements (cleaned data) alongside demo records." right={<span className="sample-tag sample-tag-large">{source === "processed_firms" ? "PROCESSED DATA" : "SYNTHETIC DEMO"}</span>} /><div className="panel detections-full-panel"><div className="table-toolbar"><label className="search-control"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by ID, location, source" /></label><select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}><option>All priorities</option><option>Critical</option><option>High</option><option>Medium</option><option>Low</option></select><button className="filter-pill"><Filter size={14} />More filters</button><span className="table-result-count">{visible.length} of {rows.length} records</span></div><DetectionsTable rows={visible} onSelect={onSelect} /><div className="table-bottom-note"><Database size={13} />{source === "processed_firms" ? "Loaded from cleaned/processed organizer FIRMS data (data/02_PROCESSED_DATA)." : "Organizer observations and external satellite feeds are not connected. These values are illustrative only."}</div></div></div>;
}
