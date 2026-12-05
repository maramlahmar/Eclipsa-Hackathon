import { ArrowUpRight, Satellite } from "lucide-react";
import { EvidenceBadge } from "../map/evidence";
import type { Detection } from "../../types";
import { useI18n } from "../../i18n/I18nContext";
import { priorityColors, sortByPriority } from "../../features/incidents/priority";
import { PriorityBadge } from "./PriorityBadge";

export function DetectionsTable({ rows, onSelect, compact = false }: {
  rows: Detection[];
  onSelect: (item: Detection) => void;
  compact?: boolean;
}) {
  const { t } = useI18n();
  const orderedRows = sortByPriority(rows);
  return (
    <div className="table-scroll">
      <table className="detection-table">
        <thead><tr><th>{t("detections.observation")}</th><th>{t("common.origin")}</th><th>{t("detections.inputSource")}</th><th>{t("detections.confidence")}</th><th>FRP</th><th>{t("detections.replayTime")}</th><th>{t("common.decision")}</th>{!compact && <th />}</tr></thead>
        <tbody>{orderedRows.map((item, index) => (
          <tr key={`${item.id}-${item.satellite}-${index}`} onClick={() => onSelect(item)}>
            <td><span className="id-cell"><span className="table-observation-dot" style={{ background: priorityColors[item.priority] }} />{item.id} <EvidenceBadge kind="satellite" label={t("evidence.satellite")} /></span></td>
            <td>{item.region}</td><td><span className="satellite-cell"><Satellite size={13} />{item.satellite}</span></td><td><span className="confidence-cell"><span className={"confidence-dot confidence-" + item.confidence.toLowerCase()} />{item.confidence}</span></td><td className="mono-cell">{item.frp.toFixed(1)} <span>MW</span></td><td className="mono-cell muted-cell">{item.acquired}</td><td><PriorityBadge level={item.priority} /></td>{!compact && <td><button className="table-action" aria-label={"View " + item.id}><ArrowUpRight size={15} /></button></td>}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
