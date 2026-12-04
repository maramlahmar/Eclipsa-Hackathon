import { useEffect, useState } from "react";
import { AlertTriangle, ArrowUpRight, Bell, ChevronRight, ShieldAlert, ShieldCheck } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { PriorityBadge } from "../../components/incidents/PriorityBadge";
import { fallbackAlerts } from "../../services/data";
import { api } from "../../services/api";
import type { AlertItem } from "../../types";

type ApiAlert = { alert_id: string; incident_id?: string; alert_type?: string; priority?: string; trigger_reason?: string; evidence?: any; previous_state?: any; new_state?: any; timestamp_utc?: string };

export function PrioritiesPage({ onAlertSelect }: { onAlertSelect: (item: AlertItem) => void }) {
  const [items, setItems] = useState<any[]>([]);
  const [source, setSource] = useState("demo");
  const [busy, setBusy] = useState(false);

  const loadAlerts = async () => {
    const res = await api.p3Alerts();
    const arr = res?.items || [];
    if (arr.length) { setItems(arr); setSource(res?.status || "api"); }
    return arr;
  };

  useEffect(() => {
    const load = async () => {
      try {
        const arr = await loadAlerts();
        if (arr.length) return;
        // No stored alerts yet: run real P3 evaluation on processed data.
        const ev = await api.p3Evaluate(15);
        if (ev?.status === "ok") {
          const res2 = await api.p3Alerts();
          const arr2 = res2?.items || [];
          if (arr2.length) { setItems(arr2); setSource("real_engine"); }
        }
      } catch {
        // fallback demo
      }
    };
    load();
  }, []);

  const runFromP1 = async () => {
    setBusy(true);
    try {
      await api.p3EvaluateFromP1(20);
      await loadAlerts();
      setSource("real_engine_p1");
    } catch {
      // ignore
    } finally {
      setBusy(false);
    }
  };

  const display: any[] = items.length ? items : fallbackAlerts.map((a, i) => ({ alert_id: a.id, incident_id: a.cluster, alert_type: ["ESCALATION","THREAT","NEW","EXPANSION"][i] || "NEW", priority: a.priority, trigger_reason: a.reason, previous_state: "previous", new_state: "new", timestamp_utc: a.latest }));
  const counts = {
    ESCALATION: display.filter(a => a.alert_type === "ESCALATION").length,
    THREAT: display.filter(a => a.alert_type === "THREAT").length,
    NEW: display.filter(a => a.alert_type === "NEW").length,
    URGENT: display.filter(a => a.alert_type === "URGENT").length,
  };

  return <div className="page-content subpage-content"><PageHeading eyebrow="P03 — ALERT BRAIN" title="Event alert history" description="Review deduplicated NEW, ESCALATION, EXPANSION, THREAT and URGENT triggers with evidence and prior state." right={<div style={{display:"flex",gap:8,alignItems:"center"}}><button className="export-button" onClick={runFromP1} disabled={busy}>{busy ? "Running..." : "Evaluate P1->P3"}</button><span className="sample-tag sample-tag-large">{source === "demo" ? "SCENARIO HISTORY" : "BACKEND P03"}</span></div>} /><div className="priority-summary-grid"><article className="priority-summary-card"><span className="summary-level summary-high">Escalation</span><b>{String(counts.ESCALATION).padStart(2,"0")}</b><small>Persistence/severity changed</small></article><article className="priority-summary-card"><span className="summary-level summary-critical">Threat</span><b>{String(counts.THREAT).padStart(2,"0")}</b><small>Geofence intersection</small></article><article className="priority-summary-card"><span className="summary-level summary-medium">New</span><b>{String(counts.NEW).padStart(2,"0")}</b><small>Candidate added</small></article><article className="priority-summary-card"><span className="summary-level summary-low">Urgent</span><b>{counts.URGENT ? String(counts.URGENT).padStart(2,"0") : "—"}</b><small>ETI undetermined unless defensible</small></article></div><div className="priority-page-grid"><section className="panel event-history-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Bell size={16} /></span><h2>Incident state timeline</h2></div><p>Identical unchanged state is suppressed; material changes remain in history.</p></div><span className="sample-tag">{display.length} EVENTS</span></div>{display.map((item, index) => <article key={item.alert_id + index} className="event-history-row"><div className="event-history-time"><span>{item.timestamp_utc || "—"}</span><i /></div><div className="event-history-content"><div><PriorityBadge level={(item.priority as any) || "Medium"} /><span className="event-trigger">{item.alert_type || "NEW"}</span><span className="event-ref">{item.alert_id}</span></div><h3>{item.incident_id || "Incident"} <small>{source === "demo" ? "scenario" : "backend"}</small></h3><p>{item.trigger_reason || ""}</p><div className="event-state"><span>{String(item.previous_state ?? "—")}</span><ChevronRight size={13} /><b>{String(item.new_state ?? "—")}</b></div><button className="text-link" onClick={() => { const f = fallbackAlerts[index % fallbackAlerts.length]; onAlertSelect(f); }}>Focus this event <ArrowUpRight size={13} /></button></div></article>)}<div className="eti-unavailable"><AlertTriangle size={15} /><span><b>URGENT not generated.</b> Estimated time of impact is undetermined because validated forecast inputs are unavailable.</span></div></section><section className="panel bulletin-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><ShieldCheck size={16} /></span><h2>Authority review</h2></div><p>Draft output — not distributed</p></div><span className="draft-state">DRAFT</span></div><div className="authority-steps"><span>Candidate assessed</span><i /><b>Institutional review required</b><i /><span>Authority approval</span><i /><span>Existing public channels</span></div><div className="bulletin-preview"><small>SAMPLE BULLETIN — INTERNAL REVIEW</small><h3>Potential wildfire activity near {fallbackAlerts[0].region}</h3><p>Illustrative scenario information requires location, source, time and affected area validation by the competent authority before publication.</p><div><AlertTriangle size={14} />No direct citizen, SMS or broadcast integration.</div></div><p className="method-note"><ShieldAlert size={14} />The platform prepares decision support. It does not issue evacuation orders or contact the public.</p></section></div></div>;
}
