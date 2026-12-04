import { useEffect, useState } from "react";
import { Activity, AlertTriangle, Database, Navigation } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { HorizonSelector, type ForecastHorizon } from "../../components/forecasts/HorizonSelector";
import { MapPanel } from "../../components/map/MapPanel";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import type { Coordinate, Detection, IncidentCluster } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function toCluster(it: any): IncidentCluster {
  const p = String(it?.priority?.priority_category || "MEDIUM").toUpperCase();
  const priority = p.includes("CRIT") || p.includes("HIGH") ? "High" : p.includes("LOW") ? "Low" : "Medium";
  const lat = Number(it.latitude ?? 0); const lon = Number(it.longitude ?? 0);
  return { id: it.incident_id || "INC", region: String(it.incident_id||"").slice(-8), zone:"", priority: priority as any, confidence: (it.priority?.confidence_label||"Medium") as any, detections:Number(it.observation_count||0), count:Number(it.observation_count||0), extent:`${Number(it.metrics?.area_km2||0).toFixed(2)} km2`, period:"", avgFrp:Number(it.positive_frp_median_mw||0), frp:Number(it.positive_frp_median_mw||0), density:"", status:"Active", window:"", areaKm2:Number(it.metrics?.area_km2||0), center:[lat,lon], coordinate:[lat,lon] } as any;
}

export function SpreadPage({ focus, selectedDetection, onDetectionSelect }: { focus: Coordinate | null; selectedDetection: string | null; onDetectionSelect: (item: Detection) => void }) {
  const { t, tStatus } = useI18n();
  const [horizon, setHorizon] = useState<ForecastHorizon>(3);
  const [forecast, setForecast] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detections, setDetections] = useState<Detection[]>([]);
  const [p1Forecasts, setP1Forecasts] = useState<any[]>([]);
  const [selectedP1, setSelectedP1] = useState<string>("");
  const [clusters, setClusters] = useState<IncidentCluster[]>([]);

  useEffect(() => { loadDetections(200).then(setDetections).catch(()=>{}); }, []);
  useEffect(() => { api.p1Incidents?.(50).then((r:any)=>{ if(r?.items) setClusters(r.items.map(toCluster)); }).catch(()=>{}); }, []);

  async function runFromP1() {
    setLoading(true); setError(null);
    try {
      const res = await api.p2ForecastFromP1(10);
      const items = res?.items || [];
      setP1Forecasts(items);
      if (items.length) { setSelectedP1(items[0].incident_id); setForecast(items[0]); }
    } catch (e: any) { setError(e.message || "Unavailable"); }
    finally { setLoading(false); }
  }
  useEffect(() => { runFromP1().catch(()=>{}); }, []);

  const activeForecast = p1Forecasts.find((f:any) => f.incident_id === selectedP1) || forecast;
  const real = (activeForecast?.forecasts || []).find((f: any) => Number(f.horizon_hours) === horizon);
  const area = real ? (real.area_km2 ?? real.area_sq_km ?? real.area ?? "-") : "-";
  const exposed = real ? (real.intersections?.length ? `${real.intersections.length} geofence(s)` : t("spread.noIntersection")) : "-";
  const activeCoord = (activeForecast?.origin_latitude != null && activeForecast?.origin_longitude != null)
    ? [Number(activeForecast.origin_latitude), Number(activeForecast.origin_longitude)] as [number, number]
    : (detections[0]?.coordinate || [36.75, 3.06] as [number, number]);
  const active = detections.find((item) => item.id === selectedDetection) || detections[0];

  return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.spread.eyebrow")} title={t("page.spread.title")} description="" />
    <div className="autopilot-actions">
      {p1Forecasts.length > 0 && <select value={selectedP1} onChange={(e)=>{ setSelectedP1(e.target.value); const f=p1Forecasts.find((x:any)=>x.incident_id===e.target.value); if(f) setForecast(f); }}><option value="">{t("common.selectIncident")}</option>{p1Forecasts.map((f:any)=><option key={f.incident_id} value={f.incident_id}>{String(f.incident_id).slice(-18)}</option>)}</select>}
      {loading && <span className="sample-tag">{t("common.updating")}</span>}
      {error && <span className="danger-text">{t("common.unavailable")}</span>}
      {activeForecast && !loading && <span className="sample-tag">{t("common.ready")}</span>}
    </div>
    <HorizonSelector value={horizon} onChange={setHorizon} />
    <div className="forecast-layout"><section className="panel forecast-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Navigation size={16} /></span><h2>{t("spread.directional")}</h2></div></div><span className="sample-tag">T+{horizon}H</span></div>
      <div className="spread-map-wrap"><MapPanel focus={activeForecast?.origin_latitude ? activeCoord : focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={detections} clusters={clusters} spread={{ coordinate: activeCoord, horizon }} /></div>
      <div className="map-footer"><span><span className="legend-symbol legend-detection" />{t("map.thermal")}</span><span><span className="legend-symbol legend-priority" />{t("spread.directional")}</span></div>
    </section>
    <aside className="forecast-side"><section className="panel forecast-result"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={16} /></span><h2>{t("spread.output")}</h2></div></div></div><div className="forecast-area"><strong>{String(area)}</strong><span>km²</span></div><div className="forecast-stat"><span>{t("spread.intersection")}</span><b>{String(exposed)}</b></div><div className="forecast-stat"><span>{t("spread.eti")}</span><b className="unknown-state">{real?.eta_minutes != null ? `${real.eta_minutes} min` : t("spread.undetermined")}</b></div><div className="forecast-stat"><span>{t("spread.modelStatus")}</span><b>{activeForecast?.status ? tStatus(String(activeForecast.status)) : (loading ? t("common.loading") : "-")}</b></div></section>
      <section className="panel forecast-inputs"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Database size={16} /></span><h2>{t("spread.inputs")}</h2></div></div></div><div className="input-status-row"><span>{t("common.wind")}</span><b>{activeForecast?.wind?.speed_kmh != null ? `${activeForecast.wind.speed_kmh} km/h` : (activeForecast ? t("spread.modelInput") : "-")}</b></div><div className="input-status-row"><span>{t("common.origin")}</span><b>{activeCoord ? `${activeCoord[0].toFixed(3)}, ${activeCoord[1].toFixed(3)}` : "-"}</b></div><div className="input-status-row"><span>{t("common.data")}</span><b>{activeForecast ? t("spread.dataP1P2") : "-"}</b></div><div className="forecast-caution"><AlertTriangle size={14} />{activeForecast?.limitations?.[0] || t("spread.etiNote")}</div></section></aside></div>
  </div>;
}
