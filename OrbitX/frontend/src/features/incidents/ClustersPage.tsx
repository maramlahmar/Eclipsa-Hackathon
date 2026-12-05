import { useEffect, useState } from "react";
import { Activity, CircleDot, Layers2, MapPinned } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import { PriorityBadge } from "../../components/incidents/PriorityBadge";
import { MapPanel } from "../../components/map/MapPanel";
import { toIncidentZones } from "../../components/map/incidentZones";
import type { Coordinate, Detection, IncidentCluster } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function toCluster(it: any): IncidentCluster {
  const p = String(it?.priority?.priority_category || "MEDIUM").toUpperCase();
  const priority = p.includes("CRIT") || p.includes("HIGH") ? "High" : p.includes("LOW") ? "Low" : "Medium";
  const lat = Number(it.latitude ?? it.centroid_latitude ?? 0);
  const lon = Number(it.longitude ?? it.centroid_longitude ?? 0);
  return {
    id: it.incident_id || "INC",
    region: `Incident ${String(it.incident_id || "").slice(-8)}`,
    zone: "",
    priority: priority as any,
    confidence: (it.priority?.confidence_label || "Medium") as any,
    detections: Number(it.observation_count || 0),
    count: Number(it.observation_count || 0),
    extent: `${Number(it.metrics?.area_km2 || 0).toFixed(2)} km2`,
    period: `${String(it.start_time_utc || "").slice(11,16)}-${String(it.end_time_utc || "").slice(11,16)}`,
    avgFrp: Number(it.positive_frp_median_mw ?? it.metrics?.positive_frp_median_mw ?? 0),
    frp: Number(it.positive_frp_median_mw ?? it.metrics?.positive_frp_median_mw ?? 0),
    density: "",
    status: "Active",
    window: `${String(it.start_time_utc || "").slice(11,16)}-${String(it.end_time_utc || "").slice(11,16)}`,
    areaKm2: Number(it.metrics?.area_km2 || 0),
    center: [lat, lon] as [number, number],
    coordinate: [lat, lon] as [number, number],
  } as any;
}

const priorityColors: Record<string,string> = { Critical: "#ef4444", High: "#f97316", Medium: "#eab308", Low: "#22c55e" };

export function ClustersPage({ focus, onSelectCluster, selectedCluster }: { focus: Coordinate | null; onSelectCluster: (cluster: IncidentCluster) => void; selectedCluster: string }) {
  const { t, tStatus } = useI18n();
  const [detections, setDetections] = useState<Detection[]>([]);
  const [p1Items, setP1Items] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);

  async function loadP1() {
    setBusy(true);
    try {
      let res = await api.p1Incidents?.(50).catch(() => null);
      if (!res?.items?.length) { await api.p1Run(1000).catch(()=>null); res = await api.p1Incidents?.(50).catch(()=>null); }
      const items = res?.items || [];
      setP1Items(items);
      if (items[0]?.incident_id && !selectedCluster) onSelectCluster(toCluster(items[0]));
    } finally { setBusy(false); }
  }

  useEffect(() => { loadDetections(300).then(setDetections).catch(()=>{}); loadP1().catch(()=>{}); }, []);

  const clusters = p1Items.map(toCluster);
  const active = clusters.find((c) => c.id === selectedCluster) || clusters[0] || null;
  const realIncident = p1Items.find((it:any)=> it.incident_id === (active?.id)) || p1Items[0] || null;

  const HN: Record<string,string> = {
    H1_WILDFIRE: t('hypothesis.H1_WILDFIRE'),
    H2_AGRICULTURAL_BURNING: t('hypothesis.H2_AGRICULTURAL_BURNING'),
    H3_INDUSTRIAL_HEAT: t('hypothesis.H3_INDUSTRIAL_HEAT'),
    H4_ISOLATED_ANOMALY: t('hypothesis.H4_ISOLATED_ANOMALY'),
  };
  const realHypotheses = (realIncident?.hypotheses?.length ? realIncident.hypotheses : []);
  const hypotheses = realHypotheses.length ? realHypotheses.slice(0,4).map((h:any)=>{ const id = h.hypothesis_id || h.hypothesis || h.name || ''; return { name: h.hypothesis_label && !/^H\d_/.test(id) ? h.hypothesis_label : (HN[id] || h.hypothesis_label || id || t('hypothesis.default')), evidence: h.evidence_summary || h.summary || h.rationale || (h.status ? `${t('common.status')}: ${tStatus(String(h.status))}` : '') }; }) : [];
  const scores = realHypotheses.length ? realHypotheses.slice(0,4).map((h:any)=>Number(h.support_score_0_100 ?? h.net_heuristic_score_0_100 ?? h.score_0_100 ?? h.score ?? 0)) : [];

  return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.clusters.eyebrow")} title={t("page.clusters.title")} description="" />
    <div className="cluster-page-grid">
      <section className="panel cluster-list-panel">
        <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Layers2 size={16} /></span><h2>{t("clusters.candidateIncidents")}</h2></div></div><span className="alert-total">{String(clusters.length).padStart(2,"0")}</span></div>
        <div className="cluster-list">{clusters.map((item) => <button key={item.id} className={"cluster-list-item " + (selectedCluster === item.id ? "cluster-list-active" : "")} onClick={() => onSelectCluster(item)}><div className="cluster-list-top"><span className="cluster-id"><span className="cluster-small-dot" style={{ background: priorityColors[item.priority] }} />{String(item.id).slice(-10)}</span><PriorityBadge level={item.priority} /></div><strong>{item.region}</strong><div className="cluster-list-meta"><span><CircleDot size={12} />{item.count} {t("common.observations")}</span><span>{item.period || "-"}</span></div></button>)}
          {!clusters.length && <div className="alert-empty">{busy ? t("common.loading") : t("common.noIncidents")}</div>}
        </div>
      </section>
      <div className="cluster-detail-column">
        <section className="panel map-panel cluster-map-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><MapPinned size={16} /></span><h2>{active?.region || "Map"}</h2>{active && <span className="sample-tag">{String(active.id).slice(-10)}</span>}</div></div></div>
          <MapPanel focus={focus || active?.coordinate || null} selectedDetection={null} onDetectionSelect={() => {}} detections={detections} zones={toIncidentZones(p1Items)} />
        </section>
        <section className="panel cluster-stats-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Activity size={16} /></span><h2>{t("clusters.hypothesisAssessment")}</h2></div></div>{active && <PriorityBadge level={active.priority as any} />}</div>
          {active ? <>
            <div className="cluster-stat-grid"><div><span>{t("clusters.observations")}</span><b>{active.count}</b></div><div><span>{t("clusters.extent")}</span><b>{active.extent}</b></div><div><span>{t("clusters.window")}</span><b>{active.period || "-"}</b></div><div><span>{t("clusters.meanFrp")}</span><b>{Number(active.avgFrp||0).toFixed(1)} <small>MW</small></b></div></div>
            <div className="hypothesis-list">{hypotheses.map((item: any, i: number) => <div className="hypothesis-row" key={item.name}><div className="hypothesis-label"><b>{item.name}</b><small>{item.evidence}</small></div><div className="hypothesis-track"><i style={{ width: (scores[i]||0) + "%" }} /></div><strong>{scores[i]||0}<small>/100</small></strong></div>)}
              {!hypotheses.length && <div className="alert-empty">{t("common.noHypothesisData")}</div>}
            </div>
          </> : <div className="alert-empty">{busy ? t("common.loading") : t("common.noIncidentSelected")}</div>}
        </section>
      </div>
    </div>
  </div>;
}
