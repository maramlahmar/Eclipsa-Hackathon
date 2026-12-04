import type { ComponentType } from "react";

export function MetricCard({ title, value, note, icon: Icon }: {
  title: string;
  value: string;
  note: string;
  icon: ComponentType<{ size?: number; strokeWidth?: number }>;
}) {
  return (
    <article className="metric-card">
      <div className="metric-topline"><span>{title}</span><span className="metric-icon"><Icon size={17} /></span></div>
      <div className="metric-value-row"><strong>{value}</strong></div>
      <div className="metric-note">{note}</div>
    </article>
  );
}
