import { CircleDot, Clock3, Layers2, Plane, ShieldCheck } from "lucide-react";
import { EvidenceBadge } from "../map/evidence";
import type { AlertItem } from "../../types";
import { PriorityBadge } from "../incidents/PriorityBadge";
import { useI18n } from "../../i18n/I18nContext";

export function AlertCard({ item, active, onSelect, onPlan, onContact }: {
  item: AlertItem;
  active: boolean;
  onSelect: () => void;
  onPlan: () => void;
  onContact?: () => void;
}) {
  const { t } = useI18n();
  const reasonMap: Record<string, string> = {
    "A new candidate incident was created.": t("alerts.newIncident"),
    "A new candidate incident was detected.": t("alerts.newIncident"),
    "Incident state was updated.": t("alerts.updateDetected"),
    "Event state changed and requires operator review.": t("alerts.updateDetected"),
  };
  const reason = item.reason ? (reasonMap[item.reason] || item.reason) : "-";
  return (
    <article className={"alert-card " + (active ? "alert-card-active" : "")}>
      <button className="alert-main" onClick={onSelect} aria-label={item.region}>
        <div className="alert-priority-row"><PriorityBadge level={item.priority} /><span className="alert-id">{item.id || "-"}</span></div>
        <div className="alert-place">{item.region || t("common.incident")}<span>{item.municipality || "-"}</span></div>
        <div className="alert-source"><EvidenceBadge kind="satellite" label="FIRMS" /></div>
        <p className="alert-reason">{reason}</p>
        <div className="alert-meta"><span><CircleDot size={12} />{item.count ?? 0}</span><span><Clock3 size={12} />{item.latest || "-"}</span></div>
      </button>
      <div className="alert-actions"><span className="cluster-link"><Layers2 size={12} />{item.cluster || "-"}</span><div className="alert-action-buttons"><button onClick={onContact} className="alert-contact"><ShieldCheck size={13} />{t("common.authorities")}</button><button onClick={onPlan} className="alert-plan"><Plane size={13} />{t("common.openMission")}</button></div></div>
    </article>
  );
}
