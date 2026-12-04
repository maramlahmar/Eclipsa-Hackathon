import { CircleDot, Clock3, Layers2, Plane, ShieldCheck } from "lucide-react";
import type { AlertItem } from "../../types";
import { PriorityBadge } from "../incidents/PriorityBadge";

export function AlertCard({ item, active, onSelect, onPlan, onContact }: {
  item: AlertItem;
  active: boolean;
  onSelect: () => void;
  onPlan: () => void;
  onContact?: () => void;
}) {
  return (
    <article className={"alert-card " + (active ? "alert-card-active" : "")}>
      <button className="alert-main" onClick={onSelect} aria-label={"Focus map on " + item.region + " alert"}>
        <div className="alert-priority-row"><PriorityBadge level={item.priority} /><span className="alert-id">{item.id || "-"}</span></div>
        <div className="alert-place">{item.region || "Incident"}<span>{item.municipality || "-"}</span></div>
        <p className="alert-reason">{item.reason || "-"}</p>
        <div className="alert-meta"><span><CircleDot size={12} />{item.count ?? 0}</span><span><Clock3 size={12} />{item.latest || "-"}</span></div>
      </button>
      <div className="alert-actions"><span className="cluster-link"><Layers2 size={12} />{item.cluster || "-"}</span><div className="alert-action-buttons"><button onClick={onContact} className="alert-contact"><ShieldCheck size={13} />Authorities</button><button onClick={onPlan} className="alert-plan"><Plane size={13} />Open mission</button></div></div>
    </article>
  );
}
