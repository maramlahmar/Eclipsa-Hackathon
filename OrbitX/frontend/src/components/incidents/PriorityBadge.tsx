import type { Priority } from "../../types";

export function PriorityBadge({ level }: { level: Priority }) {
  return <span className={"priority-badge priority-" + level.toLowerCase()}><span className="priority-dot" />{level}</span>;
}
