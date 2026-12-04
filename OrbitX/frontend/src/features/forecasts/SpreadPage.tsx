import { useEffect, useState } from "react";
import { Activity, AlertTriangle, Database, Navigation, Play, Wind } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { HorizonSelector, type ForecastHorizon } from "../../components/forecasts/HorizonSelector";
import { MapPanel } from "../../components/map/MapPanel";
import { fallbackClusters as clusterData, fallbackDetections } from "../../services/data";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import type { Coordinate, Detection } from "../../types";

export function SpreadPage({ focus, selectedDetection, onDetectionSelect }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void }) {
  const [horizon, setHorizon] = useState<ForecastHorizon>(3);
  const [forecast, setForecast] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detections, setDetections] = useState<Detection[]>(fallbackDetections);
  const [p1Forecasts, setP1Forecasts] = useState<any[]>([]);
  const [selectedP1, setSelectedP1] = useState<string>("");
  useEffect(() => { loadDetections(200).then(setDetections); }, []);
  const active = detections.find((item) => item.id === selectedDetection) || detections[0];
  const scenarios: Record<number, { area: string; exposed: string }> = { 1: { area: "2.4", exposed: "No intersection" }, 3: { area: "5.7", exposed: "1 illustrative zone" }, 6: { area: "9.1", exposed: "2 illustrative zones" } };

  async function runForecast() {
    setLoading(true); setError(null);
    try {
      const result = await api.p2Forecast(active.id);
      setForecast(result);
    } catch (e: any) {
      setError(e.message || "Backend unavailable");
    } finally { setLoading(false); }
  }

  async function runFromP1() {
    setLoading(true); setError(null);
    try {
      const res = await api.p2ForecastFromP1(10);
      const items = res?.items || [];
      setP1Forecasts(items);
      if (items.length) {
        setSelectedP1(items[0].incident_id);
        setForecast(items[0]);
      }
    } catch (e: any) {
      setError(e.message || "P1->P2 forecast failed");
    } finally { setLoading(false); }
  }

  const selectedP1Forecast = p1Forecasts.find((f:any) => f.incident_id === selectedP1) || null;
  const activeForecast = selectedP1Forecast || forecast;
  const real = (activeForecast?.forecasts || []).find((f: any) => Number(f.horizon_hours) === horizon);
  const area = real ? (real.area_km2 ?? real.area_sq_km ?? real.area ?? scenarios[horizon].area) : scenarios[horizon].area;
  const exposed = real ? (real.intersections?.length ? `${real.intersections.length} geofence(s)` : "No intersection") : scenarios[horizon].exposed;
  const activeCoord = (activeForecast?.origin_latitude != null && activeForecast?.origin_longitude != null)
    ? [Number(activeForecast.origin_latitude), Number(activeForecast.origin_longitude)] as [number, number]
    : active.coordinate;

  return <div className="page-content subpage-content"><PageHeading eyebrow="P02 — FIREFUTURE" title="Fire spread scenarios" description="Compare 1, 3 and 6 hour directional scenarios with their inputs and uncertainty." right={<span className="sample-tag sample-tag-large">SIMULATED INPUTS</span>} />
    <div className="scenario-banner"><Wind size={16} /><b>Wind assumption</b><span>NW — 24 km/h — scenario only</span><i />Terrain, land cover and validated geofences are unavailable.</div>
    <div className="autopilot-actions"><button className="primary-button" onClick={runForecast} disabled={loading}><Play size={14} />{loading ? "Running..." : "Run real P2 forecast"}</button><button className="export-button" onClick={runFromP1} disabled={loading}>{loading ? "Running..." : "Run P1->P2 batch"}</button>{error && <span className="danger-text">{error} (showing local demo fallback)</span>}{activeForecast && <span className="sample-tag">LIVE BACKEND RESULT</span>}</div>
    {p1Forecasts.length > 0 && <div className="scenario-banner"><Database size={16} /><b>P1 incidents</b><span>{p1Forecasts.length} forecasts generated from P1 clusters</span><select value={selectedP1} onChange={(e)=>{ setSelectedP1(e.target.value); const f=p1Forecasts.find((x:any)=>x.incident_id===e.target.value); if(f) setForecast(f); }}><option value="">Select P1 incident</option>{p1Forecasts.map((f:any)=><option key={f.incident_id} value={f.incident_id}>{String(f.incident_id).slice(-18)} (obs:{f.p1_observation_count ?? "-"})</option>)}</select></div>}
    <HorizonSelector value={horizon} onChange={setHorizon} />
    <div className="forecast-layout"><section className="panel forecast-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Navigation size={16} /></span><h2>Directional scenario area</h2></div><p>{active.region} — illustrative projection — not a fire perimeter</p></div><span className="sample-tag">T+{horizon}H</span></div><div className="spread-map-wrap"><MapPanel focus={activeForecast?.origin_latitude ? activeCoord : focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={detections} clusters={clusterData} spread={{ coordinate: activeCoord, horizon }} /></div><div className="map-footer"><span><span className="legend-symbol legend-detection" />Candidate location</span><span><span className="legend-symbol legend-priority" />Scenario area</span><span className="map-footer-right">OpenStreetMap background — scenario overlay</span></div></section>
      <aside className="forecast-side"><section className="panel forecast-result"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={16} /></span><h2>Scenario output</h2></div><p>{forecast ? "Backend P02 result" : "Derived demonstration values"}</p></div></div><div className="forecast-area"><strong>{String(area)}</strong><span>km²</span><small>Illustrative spread area</small></div><div className="forecast-stat"><span>Protected-zone intersection</span><b>{String(exposed)}</b></div><div className="forecast-stat"><span>Estimated time of impact</span><b className="unknown-state">Undetermined</b></div><div className="forecast-stat"><span>Scenario uncertainty</span><b>High — inputs incomplete</b></div></section><section className="panel forecast-inputs"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Database size={16} /></span><h2>Input status</h2></div></div></div><div className="input-status-row"><span>Wind</span><b>{forecast ? "Demo inputs (24 km/h)" : "Simulated — 24 km/h NW"}</b></div><div className="input-status-row"><span>Terrain / land cover</span><b>Unavailable</b></div><div className="input-status-row"><span>Geofence layer</span><b>Illustrative only</b></div><div className="input-status-row"><span>Data freshness</span><b>{forecast ? "Backend model run" : "Replay timeline"}</b></div><div className="forecast-caution"><AlertTriangle size={14} />{forecast?.limitations?.[0] || "ETI stays undetermined when inputs are insufficient. Direction and reach are not guaranteed."}</div></section></aside></div>
  </div>;
}
