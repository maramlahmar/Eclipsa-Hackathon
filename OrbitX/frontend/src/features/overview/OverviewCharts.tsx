import { Activity } from "lucide-react";
import type { Detection } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function buildActivity(detections: Detection[]) {
  const byDay = new Map<string, number>();
  detections.forEach((d) => {
    const day = String((d as any).date || (d as any).acq_datetime_utc || (d as any).acquired || "").slice(0, 10);
    if (!day) return;
    byDay.set(day, (byDay.get(day) || 0) + 1);
  });
  const entries = Array.from(byDay.entries()).sort((a,b)=>a[0].localeCompare(b[0])).slice(-7);
  return entries.map(([day, observations]) => ({ day: day.slice(5), observations }));
}

function buildFrp(detections: Detection[]) {
  const bins = [
    { range: "0-10", min: 0, max: 10, count: 0, color: "#9eaaa3" },
    { range: "10-20", min: 10, max: 20, count: 0, color: "#d4ad55" },
    { range: "20-30", min: 20, max: 30, count: 0, color: "#f18b48" },
    { range: "30+", min: 30, max: Infinity, count: 0, color: "#ef625f" },
  ];
  detections.forEach((d) => {
    const frp = Number((d as any).frp ?? (d as any).frp_mw ?? 0);
    const b = bins.find(x => frp >= x.min && frp < x.max) || bins[bins.length-1];
    b.count += 1;
  });
  return bins;
}

function ActivityChart({ series }: { series: {day:string; observations:number}[] }) {
  const { t } = useI18n();
  const width = 640; const height = 188; const left = 42; const right = 14; const top = 12; const bottom = 30;
  const plotHeight = height - top - bottom; const plotWidth = width - left - right;
  const maxY = Math.max(10, ...series.map(s=>s.observations));
  const yMax = Math.ceil(maxY / 10) * 10;
  const points = series.map((item, index) => ({
    ...item,
    x: left + (series.length === 1 ? plotWidth/2 : index * (plotWidth / (series.length - 1))),
    y: top + ((yMax - item.observations) / yMax) * plotHeight,
  }));
  const linePath = points.map((point, index) => (index === 0 ? "M " : "L ") + point.x + " " + point.y).join(" ");
  const areaPath = points.length ? (linePath + " L " + points[points.length - 1].x + " " + (height - bottom) + " L " + points[0].x + " " + (height - bottom) + " Z") : "";
  const ticks = [0, Math.round(yMax/3), Math.round((2*yMax)/3), yMax];
  return (
    <svg className="chart-svg" viewBox="0 0 640 188" role="img" aria-label={t("map.satObs")}>
      <defs><linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#e99552" stopOpacity=".27" /><stop offset="100%" stopColor="#e99552" stopOpacity=".015" /></linearGradient></defs>
      {ticks.map((tick) => { const y = top + ((yMax - tick) / yMax) * plotHeight; return <g key={tick}><line x1={left} y1={y} x2={width - right} y2={y} stroke="rgba(161, 169, 158, .15)" strokeDasharray="3 5" /><text x={left - 10} y={y + 4} textAnchor="end" className="chart-axis-label">{tick}</text></g>; })}
      {areaPath && <path d={areaPath} fill="url(#activityFill)" />}
      {linePath && <path d={linePath} fill="none" stroke="#e99552" strokeWidth="2.8" strokeLinecap="round" />}
      {points.map((point) => <g key={point.day}><circle cx={point.x} cy={point.y} r="4" fill="#e99552" stroke="#f5dfc7" strokeWidth="1.5"><title>{point.day}: {point.observations}</title></circle><text x={point.x} y={height - 7} textAnchor="middle" className="chart-axis-label">{point.day}</text></g>)}
    </svg>
  );
}

function FrpChart({ series }: { series: {range:string;count:number;color:string}[] }) {
  const width = 640; const height = 188; const left = 42; const right = 14; const top = 12; const bottom = 30;
  const plotHeight = height - top - bottom; const barWidth = 108; const gap = 26;
  const maxCount = Math.max(10, ...series.map(s=>s.count));
  const yMax = Math.ceil(maxCount / 10) * 10;
  const ticks = [0, Math.round(yMax/4), Math.round(yMax/2), Math.round(3*yMax/4), yMax];
  return (
    <svg className="chart-svg" viewBox="0 0 640 188" role="img" aria-label="FRP">
      {ticks.map((tick) => { const y = top + ((yMax - tick) / yMax) * plotHeight; return <g key={tick}><line x1={left} y1={y} x2={width - right} y2={y} stroke="rgba(161, 169, 158, .15)" strokeDasharray="3 5" /><text x={left - 10} y={y + 4} textAnchor="end" className="chart-axis-label">{tick}</text></g>; })}
      {series.map((item, index) => { const barHeight = (item.count / yMax) * plotHeight; const x = left + gap + index * (barWidth + gap * 2); const y = height - bottom - barHeight; return <g key={item.range}><rect x={x} y={y} width={barWidth} height={Math.max(0, barHeight)} rx="6" fill={item.color} fillOpacity=".72" stroke={item.color} strokeWidth="1"><title>{item.range} MW: {item.count}</title></rect><text x={x + barWidth / 2} y={y - 7} textAnchor="middle" className="chart-value-label">{item.count}</text><text x={x + barWidth / 2} y={height - 7} textAnchor="middle" className="chart-axis-label">{item.range}</text></g>; })}
    </svg>
  );
}

export function OverviewCharts({ detections = [] as Detection[] }: { detections?: Detection[] }) {
  const { t } = useI18n();
  const activity = buildActivity(detections);
  const frp = buildFrp(detections);
  const observationTotal = activity.reduce((sum, item) => sum + item.observations, 0) || detections.length;
  const frpRecordTotal = frp.reduce((sum, item) => sum + item.count, 0);
  return (
    <div className="charts-grid">
      <section className="panel chart-panel">
        <div className="panel-heading chart-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={17} /></span><h2>{t("map.satObs")}</h2></div></div><div className="chart-statline"><strong>{observationTotal}</strong><span>{t("common.observations")}</span></div></div>
        {activity.length ? <ActivityChart series={activity} /> : <div className="alert-empty">{t("common.noData")}</div>}
      </section>
      <section className="panel chart-panel">
        <div className="panel-heading chart-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={17} /></span><h2>FRP</h2></div></div><div className="chart-statline"><strong>{frpRecordTotal}</strong><span>{t("common.records")}</span></div></div>
        {frpRecordTotal ? <FrpChart series={frp} /> : <div className="alert-empty">{t("common.noData")}</div>}
      </section>
    </div>
  );
}
