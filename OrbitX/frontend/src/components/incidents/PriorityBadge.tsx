import type { Priority } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

export function PriorityBadge({ level }: { level: Priority }) {
  return <span className={"priority-badge priority-" + level.toLowerCase()}><span className="priority-dot" />{level}</span>;
}
