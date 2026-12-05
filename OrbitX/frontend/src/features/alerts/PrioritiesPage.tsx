import { useEffect, useState } from "react";
import { AlertTriangle, ArrowUpRight, Bell, ChevronRight, ShieldAlert, ShieldCheck } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { PriorityBadge } from "../../components/incidents/PriorityBadge";
import { api } from "../../services/api";
import { EvidenceBadge } from "../../components/map/evidence";
import type { AlertItem, Coordinate } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

type ApiAlert = { alert_id: string; incident_id?: string; alert_type?: string; priority?: string; trigger_reason?: string; evidence?: any; previous_state?: any; new_state?: any; timestamp_utc?: string };

export function PrioritiesPage({ onAlertSelect, onOpenAuthority }: { onAlertSelect: (item: AlertItem & { incident_id?: string }) => void; onOpenAuthority?: (item: AlertItem & { incident_id?: string }) => void }) {
  const { t, lang, tStatus } = useI18n();
  const [items, setItems] = useState<any[]>([]);
  const [source, setSource] = useState("demo");
  const [busy, setBusy] = useState(false);
  const [incidentsById, setIncidentsById] = useState<Record<string, any>>({});
  const [navError, setNavError] = useState<string | null>(null);

  const loadAlerts = async () => {
    const res = await api.p3Alerts();
    const arr = res?.items || [];
    if (arr.length) { setItems(arr); setSource(res?.status || "api"); }
    return arr;
  };

  useEffect(() => {
    const load = async () => {
      try {
        const [arr] = await Promise.all([
          loadAlerts(),
          api.p1Incidents(200).then((r: any) => {
            const map: Record<string, any> = {};
            for (const it of (r?.items || [])) {
              const id = String(it?.incident_id || it?.id || "");
              if (id) map[id] = it;
            }
            setIncidentsById(map);
          }).catch(() => undefined),
        ]);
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

  const display: any[] = items;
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
    const date = d.toLocaleDateString(lang === "ar" ? "ar-DZ" : "fr-FR", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
    const time = d.toLocaleTimeString(lang === "ar" ? "ar-DZ" : "fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false, timeZone: "UTC" });
    return { date, time };
  };
  const friendlyReason = (item: any) => {
    const reason = String(item?.trigger_reason || "").trim();
    const generic = !reason || /new candidate incident was created/i.test(reason);
    const at = String(item?.alert_type || "").toUpperCase();
    if (generic) {
      if (at === "NEW") return t("alerts.newDetected");
      if (at === "ESCALATION") return t("alerts.escalationDetected");
      if (at === "THREAT") return t("alerts.threatDetected");
      if (at === "EXPANSION") return t("alerts.expansionDetected");
      return t("alerts.updateDetected");
    }
    // Translate common backend phrases for display; preserve IDs/numbers.
    const map: Array<[RegExp, string]> = [
      [/new candidate incident was created/ig, t("alerts.newDetected")],
      [/incident escalation detected/ig, t("alerts.escalationDetected")],
      [/threat condition detected/ig, t("alerts.threatDetected")],
      [/incident expansion detected/ig, t("alerts.expansionDetected")],
      [/incident update detected/ig, t("alerts.updateDetected")],
      [/potential wildfire activity near/ig, t("authority.potentialActivity")],
    ];
    let out = reason;
    for (const [re, rep] of map) out = out.replace(re, rep);
    return out;
  };
  const resolveIncidentCoord = (item: any): Coordinate | null => {
    const incidentId = String(item?.incident_id || item?.cluster_id || "");
    const inc = incidentId ? incidentsById[incidentId] : null;
    const lat = Number(inc?.latitude ?? inc?.centroid_latitude ?? inc?.centroid?.latitude ?? item?.latitude ?? item?.raw?.latitude ?? item?.incident?.latitude);
    const lon = Number(inc?.longitude ?? inc?.centroid_longitude ?? inc?.centroid?.longitude ?? item?.longitude ?? item?.raw?.longitude ?? item?.incident?.longitude);
    if (Number.isFinite(lat) && Number.isFinite(lon)) return [lat, lon] as Coordinate;
    return null;
  };

  const toAlertItem = (item: any, index: number): (AlertItem & { incident_id?: string }) | null => {
    const incidentId = String(item?.incident_id || item?.cluster_id || "");
    const coord = resolveIncidentCoord(item);
    if (!coord) return null;
    return {
      id: item.alert_id || item.id || `AL-${index+1}`,
      priority: (item.priority || "Medium") as any,
      region: item.region || incidentId || "Incident",
      municipality: item.municipality || tStatus(item.alert_type) || "",
      coordinate: coord,
      reason: friendlyReason(item),
      count: item.observation_count ?? item.count ?? item?.raw?.observation_count ?? 0,
      latest: fmtTs(item.timestamp_utc).date,
      cluster: incidentId || "-",
      incident_id: incidentId || undefined,
    };
  };

  const focusEvent = (item: any, index: number) => {
    const mapped = toAlertItem(item, index);
    if (!mapped) {
      setNavError(`No real incident coordinates available for ${item?.incident_id || item?.alert_id || 'this event'}.`);
      return;
    }
    setNavError(null);
    // Integration: AlertBrain "focus/target event" opens Authority Coordination for the same canonical incident.
    if (onOpenAuthority) onOpenAuthority(mapped);
    else onAlertSelect(mapped);
  };

  return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.alerts.eyebrow")} title={t("page.alerts.title")} description="" /><div className="priority-summary-grid"><article className="priority-summary-card"><span className="summary-level summary-high">{t("alerts.escalation")}</span><b>{String(counts.ESCALATION).padStart(2,"0")}</b><small>{t("alerts.escalationAlerts")}</small></article><article className="priority-summary-card"><span className="summary-level summary-critical">{t("alerts.threat")}</span><b>{String(counts.THREAT).padStart(2,"0")}</b><small>{t("alerts.threatAlerts")}</small></article><article className="priority-summary-card"><span className="summary-level summary-medium">{t("alerts.new")}</span><b>{String(counts.NEW).padStart(2,"0")}</b><small>{t("alerts.newCandidateAlerts")}</small></article><article className="priority-summary-card"><span className="summary-level summary-low">{t("alerts.urgent")}</span><b>{counts.URGENT ? String(counts.URGENT).padStart(2,"0") : "00"}</b><small>{t("alerts.urgentAlerts")}</small></article></div><div className="priority-page-grid"><section className="panel event-history-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Bell size={16} /></span><h2>{t("alerts.timeline")}</h2></div><p>{t("alerts.timelineDesc")}</p></div><span className="sample-tag">{display.length} {t("common.eventsTotal")}</span></div>{navError && <div className="audit-item" style={{margin:"8px 0"}}><span>{navError}</span></div>}{display.map((item, index) => { const ts = fmtTs(item.timestamp_utc); const incidentId = String(item?.incident_id || item?.cluster_id || ""); const hasCoord = !!resolveIncidentCoord(item); return <article key={item.alert_id + index} className="event-history-row"><div className="event-history-time"><span className="event-history-date">{ts.date}</span><span className="event-history-clock">{ts.time}</span><i /></div><div className="event-history-content"><div><PriorityBadge level={(item.priority as any) || "Medium"} /><EvidenceBadge kind="satellite" label="FIRMS" /><span className="event-trigger">{tStatus(item.alert_type || "NEW")}</span><button type="button" className="text-link event-ref" onClick={() => focusEvent(item, index)} disabled={!hasCoord} title={hasCoord ? t("alerts.focusEvent") : "No real coordinates in source"}>{item.alert_id}</button></div>{incidentId ? <button type="button" className="text-link" style={{padding:0,textAlign:'inherit'}} onClick={() => focusEvent(item, index)} disabled={!hasCoord} title={hasCoord ? t("alerts.focusEvent") : "No real coordinates in source"}><h3 style={{margin:0}}>{incidentId}</h3></button> : <h3>{t("common.incident")}</h3>}<p>{friendlyReason(item)}</p><div className="event-state"><span>{String(item.previous_state) === 'NO_PRIOR_ALERT' ? t('alerts.noPriorState') : (String(item.previous_state) === 'PREVIOUS_STATE_RECORDED' ? t('alerts.previousStateRecorded') : tStatus(String(item.previous_state ?? '-')))}</span><ChevronRight size={13} /><b>{tStatus(String(item.new_state ?? '-'))}</b></div><button type="button" className="text-link" onClick={() => focusEvent(item, index)} disabled={!hasCoord}>{hasCoord ? t("alerts.focusEvent") : "No real coordinates"} <ArrowUpRight size={13} /></button></div></article>; })}<div className="method-note" style={{marginTop:10}}><span>{t("alerts.urgentNotGenerated")} {t("alerts.etiUndetermined")}</span></div></section><section className="panel bulletin-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><ShieldCheck size={16} /></span><h2>{t("alerts.authorityReview")}</h2></div><p>{t("alerts.draftOutput")}</p></div><span className="draft-state">{t("alerts.draft")}</span></div><div className="authority-steps"><span>{t("alerts.candidateAssessed")}</span><i /><b>{t("alerts.reviewRequired")}</b><i /><span>{t("alerts.authorityApproval")}</span><i /><span>{t("alerts.existingChannels")}</span></div><div className="bulletin-preview"><small>{t("alerts.sampleBulletin")}</small><h3>Potential wildfire activity near {display[0]?.region || "selected area"}</h3><p>{t("alerts.sampleBody")}</p><div><AlertTriangle size={14} />{t("alerts.noDirectCitizen")}</div></div><p className="method-note"><ShieldAlert size={14} />{t("alerts.platformPrepares")}</p></section></div></div>;
}
