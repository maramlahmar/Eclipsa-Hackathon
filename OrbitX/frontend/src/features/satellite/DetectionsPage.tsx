import { useMemo, useState } from "react";
import { Database, Filter, Search } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { DetectionsTable } from "../../components/incidents/DetectionsTable";
import { detections } from "../incidents/scenarioData";
import type { Detection } from "../../types";

export function DetectionsPage({ onSelect }: { onSelect: (item: Detection) => void }) {
  const [query, setQuery] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("All priorities");
  const visible = useMemo(() => detections.filter((item) => {
    const matchQuery = (item.id + " " + item.region + " " + item.satellite).toLowerCase().includes(query.toLowerCase());
    return matchQuery && (priorityFilter === "All priorities" || item.priority === priorityFilter);
  }), [query, priorityFilter]);
  return <div className="page-content subpage-content"><PageHeading eyebrow="INTELLIGENCE · OBSERVATION INPUTS" title="Scenario observations" description="Inspect illustrative measurements separately from candidate incident analysis." right={<span className="sample-tag sample-tag-large">SYNTHETIC DEMO</span>} /><div className="panel detections-full-panel"><div className="table-toolbar"><label className="search-control"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by ID, location, scenario source" /></label><select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}><option>All priorities</option><option>Critical</option><option>High</option><option>Medium</option><option>Low</option></select><button className="filter-pill"><Filter size={14} />More filters</button><span className="table-result-count">{visible.length} of {detections.length} scenario records</span></div><DetectionsTable rows={visible} onSelect={onSelect} /><div className="table-bottom-note"><Database size={13} />Organizer observations and external satellite feeds are not connected. These values are illustrative only.</div></div></div>;
}
