import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, ArrowUpRight, BellRing, Check, ChevronRight, Clock3, MessageSquare, ShieldAlert, ShieldCheck } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { loadAlerts } from "../../services/data";
import type { AlertItem, NotificationState, PublicWarningState } from "../../types";
import { useI18n } from "../../i18n/I18nContext";
import { demonstrationAuthorities as authorityDirectory } from "./authorityData";

const warningOrder: PublicWarningState[] = ["Not Issued", "Pending Approval", "Approved", "Broadcast", "Completed"];

function nextNotificationState(state: NotificationState) {
  if (state === "Pending") return "Sent" as const;
  if (state === "Sent") return "Acknowledged" as const;
  return state;
}

function nextWarningState(state: PublicWarningState) {
  const index = warningOrder.indexOf(state);
  return warningOrder[Math.min(warningOrder.length - 1, index + 1)];
}

export function AuthorityPage({ selectedAlertId, onOpenAlertCenter, role = "operator" }: { selectedAlertId: string | null; onOpenAlertCenter: () => void; role?: "operator" | "supervisor" | "admin" }) {
  const { t } = useI18n();
  const canCoordinate = role === "supervisor" || role === "admin";
  const [alerts, setAlerts] = useState<any[]>([]);
  const [notificationStates, setNotificationStates] = useState<Record<string, NotificationState>>(() => Object.fromEntries(authorityDirectory.map((authority) => [authority.id, authority.state])));
  useEffect(() => { loadAlerts().then(setAlerts).catch(()=>{}); }, []);
  const [warningState, setWarningState] = useState<PublicWarningState>("Not Issued");
  const selectedAlert: AlertItem | undefined = useMemo(() => alerts.find((item: any) => item.id === selectedAlertId) || alerts.find((item: any) => item.priority === "Critical" || item.priority === "HIGH") || alerts[0], [alerts, selectedAlertId]);
  const acknowledgedCount = Object.values(notificationStates).filter((state) => state === "Acknowledged").length;
  const warningActionLabel = warningState === "Not Issued" ? "Prepare for authority approval" : warningState === "Pending Approval" ? "Record authority approval" : warningState === "Approved" ? "Record external broadcast" : warningState === "Broadcast" ? "Mark coordination complete" : "Workflow complete";

  return (
    <div className="page-content subpage-content authority-page">
      <PageHeading eyebrow="EOC · AUTHORITY COORDINATION" title={t("page.authority.title")} description="" />
      <div className="authority-boundary"><ShieldAlert size={16} /><span><b>Human authorization required.</b> VIGIFEU DZ prepares institutional information; it never sends citizen SMS, publishes evacuation instructions, or contacts an authority account automatically.</span></div>
      <div className="authority-layout">
        <section className="panel authority-incident-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><BellRing size={16} /></span><h2>{t("authority.selectedIncident")}</h2></div><p>{t("authority.sharedRef")}</p></div><button className="text-link" onClick={onOpenAlertCenter}>{t("common.openAlertHistory")} <ArrowUpRight size={14} /></button></div>
          {selectedAlert ? (
          <div className="authority-incident-card"><div className="authority-incident-top"><span className={"authority-severity authority-severity-" + String(selectedAlert.priority || "medium").toLowerCase()}>{selectedAlert.priority}</span><b>{selectedAlert.id}</b><span>{selectedAlert.latest}</span></div><h3>{selectedAlert.region} - {selectedAlert.municipality || "Incident"}</h3><p>{selectedAlert.reason}</p><div className="authority-incident-meta"><span><MessageSquare size={13} />{selectedAlert.cluster}</span><span><Clock3 size={13} />{selectedAlert.count} linked observations</span></div></div>
          ) : <div className="alert-empty">{t("common.noAlertSelected")}</div>}
          
        </section>
        <section className="panel authority-status-panel">
          <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><ShieldCheck size={16} /></span><h2>{t("authority.coordinationStatus")}</h2></div><p>Registered responsibility model · {acknowledgedCount}/3 acknowledged</p></div><span className="sample-tag">SIMULATED</span></div>
          <div className="authority-step-list"><div className="authority-step-done"><Check size={14} /><span>{t("authority.incidentPrepared")}</span></div><div className={acknowledgedCount ? "authority-step-done" : "authority-step-current"}><ChevronRight size={14} /><span>{t("authority.institutionsNotified")}</span></div><div className={warningState === "Approved" || warningState === "Broadcast" || warningState === "Completed" ? "authority-step-done" : "authority-step-current"}><ChevronRight size={14} /><span>{t("authority.publicWarningAuth")}</span></div></div>
        </section>
      </div>
      <section className="panel authority-notification-panel">
        <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><MessageSquare size={16} /></span><h2>{t("authority.notifications")}</h2></div><p>Pending, sent and acknowledged states are tracked per institution.</p></div><span className="table-count">NO LIVE ACCOUNTS</span></div>
        <div className="authority-record-list">{authorityDirectory.map((authority) => { const state = notificationStates[authority.id]; return <article className="authority-record" key={authority.id}><div className="authority-record-icon"><ShieldCheck size={17} /></div><div className="authority-record-main"><div className="authority-record-heading"><h3>{authority.type}</h3><span className={"authority-notification-state authority-state-" + state.toLowerCase()}>{state}</span></div><p>{authority.responsibility}</p><small>{authority.channel} · {authority.note}</small></div><button className="secondary-button" disabled={!canCoordinate || state === "Acknowledged" || state === "Failed"} onClick={() => setNotificationStates((current) => ({ ...current, [authority.id]: nextNotificationState(state) }))}>{state === "Pending" ? "Send coordination note" : state === "Sent" ? "Record acknowledgment" : "Acknowledged"}</button></article>; })}</div>
      </section>
      <section className="panel authority-warning-panel">
        <div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><AlertTriangle size={16} /></span><h2>{t("authority.warningWorkflow")}</h2></div><p>Authority-led channels only · no citizen messaging from this prototype</p></div><span className={"authority-warning-state authority-warning-" + warningState.toLowerCase().replaceAll(" ", "-")}>{warningState}</span></div>
        <div className="authority-warning-body"><div><b>{t("authority.draftFor")} {selectedAlert?.region || "selected area"}</b><p>{t("authority.potentialActivity")} {selectedAlert?.municipality || "selected area"}. Civil Protection coordinates targeted SMS with telecom operators; Local Authorities coordinate radio/TV announcements. Both remain external, authority-controlled steps.</p></div><button className="primary-button" disabled={!canCoordinate || warningState === "Completed"} onClick={() => setWarningState(nextWarningState(warningState))}>{canCoordinate ? warningActionLabel : "Supervisor/Admin required"}</button></div>
      </section>
    </div>
  );
}