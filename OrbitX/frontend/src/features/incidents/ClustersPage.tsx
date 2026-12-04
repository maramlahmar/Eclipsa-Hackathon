import { useEffect, useState } from "react";
import { Activity, AlertTriangle, CircleDot, Layers2, MapPinned } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import { PriorityBadge } from "../../components/incidents/PriorityBadge";
import { MapPanel } from "../../components/map/MapPanel";
import { fallbackClusters as clusterData, fallbackDetections as detections } from "../../services/data";
import { priorityColors, sortByPriority } from "./priority";
import type { Coordinate, IncidentCluster } from "../../types";

export function ClustersPage({ focus, onSelectCluster, selectedCluster }: { focus: Coordinate | null; onSelectCluster: (cluster: IncidentCluster) => void; selectedCluster: string }) {
  const orderedClusters = sortByPriority(clusterData);
  const [p1Status, setP1Status] = useState<string>("demo");
  const [liveDetections, setLiveDetections] = useState(detections);
  const [p1Priorities, setP1Priorities] = useState<any[]>([]);
  const [p1Hypotheses, setP1Hypotheses] = useState<any[]>([]);
  const [p1Run, setP1Run] = useState<any>(null);
  const [p1Busy, setP1Busy] = useState(false);
  useEffect(() => {
    api.p1Candidates().then((r)=>{ if(r?.status==="real_data") setP1Status("real_data"); }).catch(()=>{});
    api.p1Priorities?.(20).then((r:any)=>{ if(r?.items?.length) setP1Priorities(r.items); }).catch(()=>{});
    api.p1Hypotheses?.(50).then((r:any)=>{ if(r?.items?.length) setP1Hypotheses(r.items); }).catch(()=>{});
    api.p1Incidents?.(20).then((r:any)=>{ if(r?.status==="ok") setP1Run(r); }).catch(()=>{});
    loadDetections(300).then(setLiveDetections);
  }, []);

  async function runP1() {
    setP1Busy(true);
    try {
      const r = await api.p1Run(1000);
      if (r?.status === "ok") setP1Run(r);
    } finally { setP1Busy(false); }
  }
  const active = clusterData.find((item) => item.id === selectedCluster) || orderedClusters[0];
  const scores = active.id === "CL-028" ? [72, 38, 12, 19] : active.id === "CL-024" ? [64, 43, 10, 34] : [49, 46, 14, 41];
  const defaultHypotheses = [
    { name: "Potential wildfire", evidence: "Persistence + nearby thermal observations" },
    { name: "Agricultural burn", evidence: "Land use / permit context unavailable" },
    { name: "Persistent industrial heat", evidence: "Facility context unavailable" },
    { name: "Isolated anomaly", evidence: "Short observation history" },
  ];
  const hypotheses = p1Hypotheses.length ? p1Hypotheses.slice(0,4).map((h:any)=>({ name: h.hypothesis_label || h.hypothesis || h.name || "Hypothesis", evidence: h.evidence_summary || h.summary || `Score: ${h.score ?? h.hypothesis_score ?? "-"}` })) : defaultHypotheses;
  const scoreVals = p1Hypotheses.length ? p1Hypotheses.slice(0,4).map((h:any)=>Number(h.score ?? h.hypothesis_score ?? 0)) : scores;
  return <div className="page-content subpage-content"><PageHeading eyebrow="P01 · FIREFINGERPRINT" title="Incident intelligence" description="Review candidate incidents, spatial grouping and four independent hypotheses." right={<div style={{display:"flex",gap:8,alignItems:"center"}}><button className="export-button" onClick={runP1} disabled={p1Busy}>{p1Busy ? "Running P1..." : "Run P1 clustering"}</button><span className="sample-tag sample-tag-large">{p1Status==="real_data" ? "P1 DATA CONNECTED" : "ILLUSTRATIVE RULE OUTPUT"}</span></div>} /><div className="cluster-page-grid"><section className="panel cluster-list-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Layers2 size={16} /></span><h2>Candidate incidents</h2></div><p>Potential events · not confirmed fires · critical first</p></div><span className="alert-total">04</span></div><div className="cluster-list">{orderedClusters.map((item) => <button key={item.id} className={"cluster-list-item " + (selectedCluster === item.id ? "cluster-list-active" : "")} onClick={() => onSelectCluster(item)}><div className="cluster-list-top"><span className="cluster-id"><span className="cluster-small-dot" style={{ background: priorityColors[item.priority] }} />{item.id}</span><PriorityBadge level={item.priority} /></div><strong>{item.region}</strong><div className="cluster-list-meta"><span><CircleDot size={12} />{item.count} observations</span><span>{item.period}</span></div></button>)}</div></section><div className="cluster-detail-column"><section className="panel map-panel cluster-map-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>{active.region}</h2><span className="sample-tag">{active.id}</span></div><p>Scenario location · schematic map</p></div></div><MapPanel focus={focus || active.coordinate} selectedDetection={null} onDetectionSelect={() => {}} detections={liveDetections} clusters={clusterData} /></section><section className="panel cluster-stats-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Activity size={16} /></span><h2>Hypothesis assessment</h2></div><p>Four explainable signals · calibration and reference data unavailable</p></div><PriorityBadge level={active.priority} /></div><div className="cluster-stat-grid"><div><span>Observations</span><b>{active.count} <small>sample</small></b></div><div><span>Extent</span><b>{active.extent} <small>demo</small></b></div><div><span>Observation window</span><b>{active.period}</b></div><div><span>Mean FRP</span><b>{active.avgFrp} <small>MW · sample</small></b></div></div><div className="hypothesis-list">{hypotheses.map((item, i) => <div className="hypothesis-row" key={item.name}><div className="hypothesis-label"><b>{item.name}</b><small>{item.evidence}</small></div><div className="hypothesis-track"><i style={{ width: scores[i] + "%" }} /></div><strong>{scores[i]}<small>/100</small></strong></div>)}</div><div className="cluster-explainer"><AlertTriangle size={14} /><span>Rule scores are a reproducible demo only, not calibrated probabilities. Missing context is unknown, not evidence of no fire.</span></div>
        {p1Run && <div className="cluster-explainer"><Activity size={14} /><span>On-demand P01 run: {p1Run.incident_count ?? p1Run.count ?? 0} cluster incidents ({p1Run.config?.rows_loaded ?? "?"} rows, eps={p1Run.config?.eps_km ?? "?"}km, min_samples={p1Run.config?.min_samples ?? "?"}).</span></div>}
        {p1Run?.incidents?.length > 0 && <div style={{marginTop:12, maxHeight:260, overflow:'auto'}}><table style={{width:'100%', borderCollapse:'collapse', fontSize:12}}><thead><tr><th style={{textAlign:'left', padding:'6px 4px'}}>Cluster ID</th><th style={{textAlign:'left', padding:'6px 4px'}}>Obs</th><th style={{textAlign:'left', padding:'6px 4px'}}>Lat</th><th style={{textAlign:'left', padding:'6px 4px'}}>Lon</th><th style={{textAlign:'left', padding:'6px 4px'}}>Mean FRP</th><th style={{textAlign:'left', padding:'6px 4px'}}>Window start</th></tr></thead><tbody>{p1Run.incidents.slice(0,20).map((inc:any)=>(<tr key={inc.incident_id}><td style={{padding:'6px 4px', fontFamily:'monospace'}}>{String(inc.incident_id).slice(-28)}</td><td style={{padding:'6px 4px'}}>{inc.observation_count ?? '-'}</td><td style={{padding:'6px 4px'}}>{inc.centroid_latitude ?? '-'}</td><td style={{padding:'6px 4px'}}>{inc.centroid_longitude ?? '-'}</td><td style={{padding:'6px 4px'}}>{inc.mean_frp_mw ?? '-'}</td><td style={{padding:'6px 4px'}}>{inc.start_time_utc ?? '-'}</td></tr>))}</tbody></table></div>}</section></div></div></div>;
}
