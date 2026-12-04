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
        await api.p3EvaluateFromP1(15).catch(() => api.p3Evaluate(15));
        const res2 = await api.p3Alerts();
        const arr2 = res2?.items || [];
        if (arr2.length) { setItems(arr2); setSource("real_engine"); }
      } catch {
        // fallback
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
  const fmtTs = (v: any) => {
    const raw = String(v || "");
    const d = new Date(raw);
    if (!raw || Number.isNaN(d.getTime())) return { date: raw || "-", time: "" };
    const date = d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
    const time = d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false, timeZone: "UTC" });
    return { date, time };
  };
  const friendlyReason = (item: any) => {
    const reason = String(item?.trigger_reason || "").trim();
    const generic = !reason || /new candidate incident was created/i.test(reason);
    if (!generic) return reason;
    const t = String(item?.alert_type || "").toUpperCase();
    if (t === "NEW") return "New candidate incident detected.";
    if (t === "ESCALATION") return "Incident escalation detected.";
    if (t === "THREAT") return "Threat condition detected.";
    if (t === "EXPANSION") return "Incident expansion detected.";
    return "Incident update detected.";
  };
  const toAlertItem = (item: any, index: number): AlertItem => ({
    id: item.alert_id || item.id || `AL-${index+1}`,
    priority: (item.priority || "Medium") as any,
    region: item.region || item.incident_id || "Incident",
    municipality: item.municipality || item.alert_type || "",
    coordinate: [Number(item.latitude || 36.75), Number(item.longitude || 3.06)] as any,
    reason: friendlyReason(item),
    count: item.observation_count ?? item.count ?? 0,
    latest: fmtTs(item.timestamp_utc).date,
    cluster: item.incident_id || item.cluster_id || "-",
  });

  return <div className="page-content subpage-content"><PageHeading eyebrow="AlertBrain" title="Event alert history" description="" /><div className="priority-summary-grid"><article className="priority-summary-card"><span className="summary-level summary-high">Escalation</span><b>{String(counts.ESCALATION).padStart(2,"0")}</b><small>Escalation alerts</small></article><article className="priority-summary-card"><span className="summary-level summary-critical">Threat</span><b>{String(counts.THREAT).padStart(2,"0")}</b><small>Threat alerts</small></article><article className="priority-summary-card"><span className="summary-level summary-medium">New</span><b>{String(counts.NEW).padStart(2,"0")}</b><small>New candidate alerts</small></article><article className="priority-summary-card"><span className="summary-level summary-low">Urgent</span><b>{counts.URGENT ? String(counts.URGENT).padStart(2,"0") : "00"}</b><small>Urgent alerts</small></article></div><div className="priority-page-grid"><section className="panel event-history-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Bell size={16} /></span><h2>Incident state timeline</h2></div><p>Identical unchanged state is suppressed; material changes remain in history.</p></div><span className="sample-tag">{display.length} events total</span></div>{display.map((item, index) => { const ts = fmtTs(item.timestamp_utc); return <article key={item.alert_id + index} className="event-history-row"><div className="event-history-time"><span className="event-history-date">{ts.date}</span><span className="event-history-clock">{ts.time}</span><i /></div><div className="event-history-content"><div><PriorityBadge level={(item.priority as any) || "Medium"} /><span className="event-trigger">{item.alert_type || "NEW"}</span><span className="event-ref">{item.alert_id}</span></div><h3>{item.incident_id || "Incident"}</h3><p>{friendlyReason(item)}</p><div className="event-state"><span>{String(item.previous_state ?? "-")}</span><ChevronRight size={13} /><b>{String(item.new_state ?? "-")}</b></div><button className="text-link" onClick={() => onAlertSelect(toAlertItem(item, index))}>Focus this event <ArrowUpRight size={13} /></button></div></article>; })}<div className="eti-unavailable"><AlertTriangle size={15} /><span><b>URGENT not generated.</b> Estimated time of impact is undetermined because validated forecast inputs are unavailable.</span></div></section><section className="panel bulletin-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><ShieldCheck size={16} /></span><h2>Authority review</h2></div><p>Draft output — not distributed</p></div><span className="draft-state">DRAFT</span></div><div className="authority-steps"><span>Candidate assessed</span><i /><b>Institutional review required</b><i /><span>Authority approval</span><i /><span>Existing public channels</span></div><div className="bulletin-preview"><small>SAMPLE BULLETIN — INTERNAL REVIEW</small><h3>Potential wildfire activity near {fallbackAlerts[0].region}</h3><p>Illustrative scenario information requires location, source, time and affected area validation by the competent authority before publication.</p><div><AlertTriangle size={14} />No direct citizen, SMS or broadcast integration.</div></div><p className="method-note"><ShieldAlert size={14} />The platform prepares decision support. It does not issue evacuation orders or contact the public.</p></section></div></div>;
}
