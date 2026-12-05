import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, ArrowUpRight, BellRing, Check, ChevronRight, Clock3, MessageSquare, ShieldAlert, ShieldCheck } from "lucide-react";
import { EvidenceBadge } from "../../components/map/evidence";
import { PageHeading } from "../../components/layout/PageHeading";
import { api } from "../../services/api";
import type { AlertItem, NotificationState, PublicWarningState } from "../../types";
import { useI18n } from "../../i18n/I18nContext";
import { demonstrationAuthorities as authorityDirectory } from "./authorityData";

const warningOrder: PublicWarningState[] = ["Not Issued", "Pending Approval", "Approved", "Broadcast", "Completed"];

function nextNotificationState(state: NotificationState) {
  if (state === "Pending") return "Sent" as const;
  if (state === "Sent") return "Acknowledged" as const;
  return state;
}

function mapWarningStatus(s?: string | null): PublicWarningState {
  const v = String(s || "").toUpperCase();
  if (v === "APPROVED") return "Approved";
  if (v === "BROADCAST" || v === "BROADCASTED") return "Broadcast";
  if (v === "COMPLETED") return "Completed";
  if (v === "PENDING_APPROVAL" || v === "DRAFT") return "Pending Approval";
  return "Not Issued";
}

export function AuthorityPage({ selectedAlertId, onOpenAlertCenter, role = "operator" }: { selectedAlertId: string | null; onOpenAlertCenter: () => void; role?: "operator" | "supervisor" | "admin" }) {
  const { t, tStatus } = useI18n();
  const canCoordinate = role === "supervisor" || role === "admin";
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [notificationStates, setNotificationStates] = useState<Record<string, NotificationState>>(() => Object.fromEntries(authorityDirectory.map((authority) => [authority.id, authority.state])));
  const [warningState, setWarningState] = useState<PublicWarningState>("Not Issued");
  const [warningId, setWarningId] = useState<string | null>(null);
  const [provider, setProvider] = useState<any>({ configured: false, status: "NOT_CONFIGURED", message: "No SMS/public-warning provider configured. External integration required before any real citizen messaging.", delivery_tracking: "UNAVAILABLE" });
  const [actionLog, setActionLog] = useState<string[]>(["No SMS/public-warning provider configured. No messages are sent to citizens."]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.p3Alerts().then((res: any) => {
      const items = (res?.items || []).map((item: any, index: number) => ({
        id: item.alert_id || item.id || `AL-${index + 1}`,
        priority: (item.priority || "Medium") as any,
        region: item.incident_id || "Incident",
        municipality: tStatus(item.alert_type) || "",
        coordinate: [Number(item.latitude ?? 0), Number(item.longitude ?? 0)] as any,
        reason: item.trigger_reason || item.explanation || "",
        count: item.observation_count ?? 0,
        latest: item.timestamp_utc || item.created_at_utc || "",
        cluster: item.incident_id || "-",
      }));
      setAlerts(items);
    }).catch(() => setAlerts([]));
  }, []);

  const selectedAlert: AlertItem | undefined = useMemo(() => alerts.find((item: any) => item.id === selectedAlertId) || alerts.find((item: any) => item.priority === "Critical" || item.priority === "High") || alerts[0], [alerts, selectedAlertId]);

  async function refreshWarnings(alertId?: string) {
    if (!alertId) return;
    try {
      const res: any = await api.p3PublicWarnings({ alertId, limit: 20 });
      if (res?.provider) setProvider(res.provider);
      const item = (res?.items || [])[0];
      if (item) { setWarningId(item.warning_id); setWarningState(mapWarningStatus(item.status)); }
      else { setWarningId(null); setWarningState("Not Issued"); }
    } catch { /* keep local state */ }
  }
  useEffect(() => { void refreshWarnings(selectedAlert?.id); }, [selectedAlert?.id]);

  function record(message: string) { setActionLog((prev) => [message, ...prev].slice(0, 8)); }

  async function createDraft() {
    if (!selectedAlert || busy) return;
    setBusy(true);
    try {
      const res: any = await api.p3CreatePublicWarning({
        alert_id: selectedAlert.id,
        incident_id: selectedAlert.cluster || selectedAlert.region,
        region: `${selectedAlert.region}${selectedAlert.municipality ? ` - ${selectedAlert.municipality}` : ""}`,
        message: `VIGIFEU DZ advisory (draft): ${selectedAlert.reason} Incident ${selectedAlert.cluster}. Human approval required before any public release.`,
        actor: "EOC_OPERATOR",
      });
      if (res?.item) { setWarningId(res.item.warning_id); setWarningState(mapWarningStatus(res.item.status)); record(`Draft created (${res.item.warning_id}) - pending human approval.`); }
      if (res?.provider) setProvider(res.provider);
    } catch { record("Draft creation failed (backend unavailable)."); }
    setBusy(false);
  }

  async function approveWarning() {
    if (!warningId || busy || !canCoordinate) return;
    setBusy(true);
    try {
      const res: any = await api.p3ApprovePublicWarning(warningId, { actor: role.toUpperCase(), note: "Approved by EOC authority for institutional handoff." });
      if (res?.item) { setWarningState(mapWarningStatus(res.item.status)); record(`Approved by ${role} (${warningId}).`); }
      if (res?.provider) setProvider(res.provider);
    } catch { record("Approval failed."); }
    setBusy(false);
  }

  async function broadcastWarning() {
    if (!warningId || busy || !canCoordinate) return;
    setBusy(true);
    try {
      const res: any = await api.p3BroadcastPublicWarning(warningId, { actor: role.toUpperCase(), channel: "INSTITUTIONAL_HANDOFF" });
      if (res?.provider) setProvider(res.provider);
      if (res?.status === "provider_not_configured") {
        record("Broadcast blocked: SMS/public-warning provider NOT configured. No message was sent.");
        if (res?.item) setWarningState(mapWarningStatus(res.item.status));
      } else if (res?.status === "approval_required") {
        record("Broadcast blocked: human approval required.");
      } else if (res?.item) {
        setWarningState(mapWarningStatus(res.item.status));
        record(`Broadcast status: ${res?.status}`);
      }
    } catch { record("Broadcast request failed."); }
    setBusy(false);
  }

  const nextLabel = !warningId ? "Create draft (pending approval)" : warningState === "Pending Approval" ? "Approve warning (human)" : warningState === "Approved" ? "Attempt broadcast (provider required)" : "Workflow complete";
  const nextAction = !warningId ? createDraft : warningState === "Pending Approval" ? approveWarning : warningState === "Approved" ? broadcastWarning : async () => {};

  return (
    <div className="page-content subpage-content authority-page">
      <PageHeading eyebrow="EOC � AUTHORITY COORDINATION" title={t("page.authority.title")} description="" />
      <div className="authority-boundary"><ShieldAlert size={16} /><span><b>{t("authority.humanRequired")}</b> {t("authority.humanBody")}</span></div>
      <div className="authority-layout">
        <section className="panel authority-incident-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><BellRing size={16} /></span><h2>{t("authority.selectedIncident")}</h2></div><p>{t("authority.sharedRef")}</p></div><button className="text-link" onClick={onOpenAlertCenter}>{t("common.openAlertHistory")} <ArrowUpRight size={14} /></button></div>
          {selectedAlert ? (
          <div className="authority-incident-card"><div className="authority-incident-top"><EvidenceBadge kind="satellite" label="FIRMS" /><span className={"authority-severity authority-severity-" + String(selectedAlert.priority || "medium").toLowerCase()}>{tStatus(String(selectedAlert.priority || ""))}</span><b>{selectedAlert.id}</b><span>{selectedAlert.latest}</span></div><h3>{selectedAlert.region} - {selectedAlert.municipality || "Incident"}</h3><p>{selectedAlert.reason}</p><div className="authority-incident-meta"><span><MessageSquare size={13} />{selectedAlert.cluster}</span><span><Clock3 size={13} />{selectedAlert.count} {t("evidence.linkedObservations")}</span></div></div>
          ) : <div className="alert-empty">{t("common.noAlertSelected")}</div>}

          <div style={{marginTop:12, padding:12, border:"1px solid rgba(255,255,255,0.08)", borderRadius:10}}>
            <div style={{display:"flex", justifyContent:"space-between", gap:12, alignItems:"center", flexWrap:"wrap"}}>
              <div><b>Public warning workflow</b><div style={{opacity:.8, fontSize:12}}>Draft → Pending approval → Approved → Broadcast (blocked if no provider). Human approval required.</div></div>
              <div style={{fontSize:12, padding:"4px 8px", borderRadius:999, border:"1px solid rgba(255,180,0,.4)"}}>SMS provider: {String(provider?.status || "NOT_CONFIGURED")}</div>
            </div>
            <div style={{marginTop:8, fontSize:12, opacity:.85}}>Warning ID: {warningId || "none"} · Status: {warningState} · Delivery: {provider?.configured ? "provider configured" : "NOT CONFIGURED (no message sent)"}</div>
            <div style={{marginTop:8, fontSize:12, opacity:.8}}>{provider?.message || "No SMS/public-warning provider configured. External integration required before any real citizen messaging."}</div>
            <div style={{marginTop:10, display:"flex", gap:8, flexWrap:"wrap"}}>
              <button className="secondary-button" disabled={busy || !selectedAlert || (warningState !== "Not Issued" && !warningId)} onClick={() => void createDraft()}>Create draft</button>
              <button className="secondary-button" disabled={busy || !warningId || !canCoordinate || warningState !== "Pending Approval"} onClick={() => void approveWarning()}>Approve (human)</button>
              <button className="primary-button" disabled={busy || !warningId || !canCoordinate || warningState !== "Approved"} onClick={() => void broadcastWarning()}>Broadcast</button>
            </div>
            {!canCoordinate && <div style={{marginTop:8, fontSize:12, color:"#ffcc80"}}>Read-only role: supervisor/admin approval required for approval/broadcast actions.</div>}
            <div style={{marginTop:10, fontSize:12}}>
              <b>Audit log</b>
              <ul style={{margin:"6px 0 0 16px"}}>
                {actionLog.map((l, i) => <li key={i}>{l}</li>)}
              </ul>
            </div>
          </div>

        </section>
        <section className="panel authority-status-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon green-icon"><ShieldCheck size={16} /></span><h2>{t("authority.notifStatus")}</h2></div><p>{t("authority.notifDesc")}</p></div><span className="meta-pill meta-pill-dim">Simulated coordination</span></div>
          <div className="authority-status-list">
            {authorityDirectory.map((authority) => {
              const state = notificationStates[authority.id] ?? authority.state;
              return (
                <div key={authority.id} className="authority-status-card">
                  <div className="authority-status-top"><div><div className="authority-type">{authority.type}</div><div className="authority-responsibility">{authority.responsibility}</div></div><span className={"authority-state authority-state-" + state.toLowerCase()}>{tStatus(state)}</span></div>
                  <div className="authority-contact">Channel: {authority.channel}</div>
                  <div className="authority-contact-note">{authority.note}</div>
                  <button className="secondary-button" disabled={!canCoordinate} onClick={() => { setNotificationStates((prev) => ({ ...prev, [authority.id]: nextNotificationState(state) })); record(`${authority.type} notification marked ${nextNotificationState(state)} (local handoff log).`); }}>{t("authority.markAs")} {tStatus(nextNotificationState(state))}</button>
                </div>
              );
            })}
          </div>
          <div className="authority-limit">{t("authority.trackedStates")}</div>
        </section>
      </div>
    </div>
  );
}
