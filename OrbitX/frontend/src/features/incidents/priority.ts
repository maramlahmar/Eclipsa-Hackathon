import type { Priority } from "../../types";

export const priorityColors: Record<Priority, string> = {
  Critical: "#ff625f",
  High: "#ff963d",
  Medium: "#e9bf56",
  Low: "#20aee7",
};

const priorityRank: Record<Priority, number> = { Critical: 0, High: 1, Medium: 2, Low: 3 };

export function sortByPriority<T extends { priority: Priority }>(items: readonly T[]) {
  return [...items].sort((a, b) => priorityRank[a.priority] - priorityRank[b.priority]);
}
