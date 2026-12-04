import { Activity } from "lucide-react";

const activitySeries = [
  { day: "Mon", observations: 18 }, { day: "Tue", observations: 24 },
  { day: "Wed", observations: 20 }, { day: "Thu", observations: 34 },
  { day: "Fri", observations: 27 }, { day: "Sat", observations: 42 },
  { day: "Sun", observations: 36 },
];

const frpSeries = [
  { range: "0–10", count: 21, color: "#9eaaa3" },
  { range: "10–20", count: 32, color: "#d4ad55" },
  { range: "20–30", count: 18, color: "#f18b48" },
  { range: "30+", count: 9, color: "#ef625f" },
];

function ActivityChart() {
  const width = 640;
  const height = 188;
  const left = 42;
  const right = 14;
  const top = 12;
  const bottom = 30;
  const plotHeight = height - top - bottom;
  const plotWidth = width - left - right;
  const points = activitySeries.map((item, index) => ({
    ...item,
    x: left + index * (plotWidth / (activitySeries.length - 1)),
    y: top + ((50 - item.observations) / 50) * plotHeight,
  }));
  const linePath = points.map((point, index) => (index === 0 ? "M " : "L ") + point.x + " " + point.y).join(" ");
  const areaPath = linePath + " L " + points[points.length - 1].x + " " + (height - bottom) + " L " + points[0].x + " " + (height - bottom) + " Z";
  const ticks = [0, 15, 30, 45];
  return (
    <svg className="chart-svg" viewBox="0 0 640 188" role="img" aria-label="Illustrative sample observations by day">
      <defs><linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#e99552" stopOpacity=".27" /><stop offset="100%" stopColor="#e99552" stopOpacity=".015" /></linearGradient></defs>
      {ticks.map((tick) => { const y = top + ((50 - tick) / 50) * plotHeight; return <g key={tick}><line x1={left} y1={y} x2={width - right} y2={y} stroke="rgba(161, 169, 158, .15)" strokeDasharray="3 5" /><text x={left - 10} y={y + 4} textAnchor="end" className="chart-axis-label">{tick}</text></g>; })}
      <path d={areaPath} fill="url(#activityFill)" />
      <path d={linePath} fill="none" stroke="#e99552" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((point) => <g key={point.day}><circle cx={point.x} cy={point.y} r="4" fill="#e99552" stroke="#f5dfc7" strokeWidth="1.5"><title>{point.day}: {point.observations} sample observations</title></circle><text x={point.x} y={height - 7} textAnchor="middle" className="chart-axis-label">{point.day}</text></g>)}
    </svg>
  );
}

function FrpChart() {
  const width = 640;
  const height = 188;
  const top = 12;
  const bottom = 30;
  const left = 42;
  const right = 14;
  const plotHeight = height - top - bottom;
  const plotWidth = width - left - right;
  const barWidth = 52;
  const gap = (plotWidth - barWidth * frpSeries.length) / (frpSeries.length * 2);
  const ticks = [0, 10, 20, 30, 40];
  return (
    <svg className="chart-svg" viewBox="0 0 640 188" role="img" aria-label="Illustrative sample fire radiative power ranges in megawatts">
      {ticks.map((tick) => { const y = top + ((40 - tick) / 40) * plotHeight; return <g key={tick}><line x1={left} y1={y} x2={width - right} y2={y} stroke="rgba(161, 169, 158, .15)" strokeDasharray="3 5" /><text x={left - 10} y={y + 4} textAnchor="end" className="chart-axis-label">{tick}</text></g>; })}
      {frpSeries.map((item, index) => { const barHeight = (item.count / 40) * plotHeight; const x = left + gap + index * (barWidth + gap * 2); const y = height - bottom - barHeight; return <g key={item.range}><rect x={x} y={y} width={barWidth} height={barHeight} rx="6" fill={item.color} fillOpacity=".9"><title>{item.range} MW: {item.count} sample observations</title></rect><text x={x + barWidth / 2} y={height - 7} textAnchor="middle" className="chart-axis-label">{item.range}</text></g>; })}
    </svg>
  );
}

export function OverviewCharts() {
  const observationTotal = activitySeries.reduce((total, item) => total + item.observations, 0);
  const frpRecordTotal = frpSeries.reduce((total, item) => total + item.count, 0);
  return (
    <div className="chart-grid">
      <section className="panel chart-panel">
        <div className="panel-heading chart-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={17} /></span><h2>Observation activity</h2></div><p>Number of satellite observations by day</p></div><span className="chart-period">Past 7 days</span></div>
        <div className="chart-statline"><strong>{observationTotal}</strong><span>sample observations</span><span className="chart-note-chip">Illustrative trend</span></div>
        <div className="chart-canvas"><ActivityChart /></div>
      </section>
      <section className="panel chart-panel">
        <div className="panel-heading chart-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={17} /></span><h2>FRP distribution</h2></div><p>Sample detections grouped by fire radiative power</p></div><span className="chart-period">MW</span></div>
        <div className="chart-statline"><strong>{frpRecordTotal}</strong><span>sample records grouped</span><span className="chart-note-chip">Not a severity score</span></div>
        <div className="chart-canvas"><FrpChart /></div>
      </section>
    </div>
  );
}
