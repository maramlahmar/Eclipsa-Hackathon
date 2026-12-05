import { useEffect, useState } from "react";
import { Activity, AlertTriangle, Database, Navigation } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { HorizonSelector, type ForecastHorizon } from "../../components/forecasts/HorizonSelector";
import { MapPanel } from "../../components/map/MapPanel";
import { toIncidentZones } from "../../components/map/incidentZones";
import { api } from "../../services/api";
import { loadDetections } from "../../services/data";
import type { Coordinate, Detection, IncidentZone } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function finiteNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatAreaKm2(value: number | null): string {
  if (value === null) return "â€”";
  if (value >= 100) return value.toFixed(0);
  if (value >= 10) return value.toFixed(1);
  return value.toFixed(2);
}

function formatEti(eti: any, undetermined: string, etaMinutes?: unknown): string {
  const min = finiteNumber(eti?.eti_hours_min);
  const max = finiteNumber(eti?.eti_hours_max);
  if (String(eti?.eti_status || "") === "bounded_interval" && min !== null && max !== null) {
    return `(${min}, ${max}] h`;
  }
  const legacyEta = finiteNumber(etaMinutes);
  if (legacyEta !== null) return `${legacyEta} min`;
  return undetermined;
}

function formatIntersections(forecast: any, horizon: number, noIntersection: string): string {
  const rows = Array.isArray(forecast?.geofence_intersections)
    ? forecast.geofence_intersections
    : Array.isArray(forecast?.intersections)
      ? forecast.intersections
      : [];
  const zones = new Set<string>();
  for (const row of rows) {
    if (row?.intersects === false) continue;
    if (row?.horizon_hours != null && Number(row.horizon_hours) !== horizon) continue;
    const label = String(row?.name || row?.zone_id || "").trim();
    if (label) zones.add(label);
  }
  const names = Array.from(zones);
  if (names.length === 1) return names[0];
  if (names.length > 1) return `${names.length} zones`;
  return noIntersection;
}

function geoJsonCentroid(geometry: any): Coordinate | null {
  const points: number[][] = [];
  const collect = (node: any) => {
    if (!Array.isArray(node)) return;
    if (node.length >= 2 && typeof node[0] === "number" && typeof node[1] === "number") {
      points.push([node[0], node[1]]);
      return;
    }
    for (const child of node) collect(child);
  };
  collect(geometry?.coordinates);
  if (!points.length) return null;
  const sum = points.reduce((acc, point) => [acc[0] + point[0], acc[1] + point[1]], [0, 0]);
  return [sum[1] / points.length, sum[0] / points.length];
}

function formatWind(forecast: any): string | null {
  const weather = forecast?.weather_used || {};
  const speed = finiteNumber(weather.wind_speed_kmh) ?? finiteNumber(forecast?.wind?.speed_kmh);
  if (speed === null) return null;
  const bearing = finiteNumber(weather.wind_bearing_deg);
  const speedText = Number.isInteger(speed) ? speed.toFixed(0) : speed.toFixed(1);
  const bearingText = bearing === null ? null : (Number.isInteger(bearing) ? bearing.toFixed(0) : bearing.toFixed(1));
  return bearingText === null ? speedText + " km/h" : speedText + " km/h @ " + bearingText + "Â°";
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
  const [zones, setZones] = useState<IncidentZone[]>([]);
  const [batchLimitations, setBatchLimitations] = useState<string[]>([]);
  const [association, setAssociation] = useState<any | null>(null);

  useEffect(() => { loadDetections(200).then(setDetections).catch(()=>{}); }, []);
  useEffect(() => { api.p1Incidents?.(50).then((r:any)=>{ if(r?.items) setZones(toIncidentZones(r.items)); }).catch(()=>{}); }, []);

  async function runFromP1() {
    setLoading(true); setError(null);
    try {
      const res = await api.p2ForecastFromP1(10);
      const items = res?.items || [];
      setP1Forecasts(items);
      setBatchLimitations(Array.isArray(res?.limitations) ? res.limitations : []);
      if (items.length) { setSelectedP1(items[0].incident_id); setForecast(items[0]); }
    } catch (e: any) { setError(e.message || "Unavailable"); }
    finally { setLoading(false); }
  }
  useEffect(() => { runFromP1().catch(()=>{}); }, []);

  const activeForecast = p1Forecasts.find((f:any) => f.incident_id === selectedP1) || forecast;
  const real = (activeForecast?.forecasts || []).find((f: any) => Number(f.horizon_hours) === horizon);

  useEffect(() => {
    const id = String(activeForecast?.incident_id || selectedP1 || "");
    if (!id) { setAssociation(null); return; }
    api.p2GeofenceAssociation(id).then(setAssociation).catch(() => setAssociation(null));
  }, [activeForecast?.incident_id, selectedP1]);
  const areaKm2 = real
    ? finiteNumber(real.scenario_area_km2) ??
      finiteNumber(real.area_km2) ??
      finiteNumber(real.area_sq_km) ??
      finiteNumber(real.area)
    : null;
  const area = formatAreaKm2(areaKm2);
  const geofenceUnavailable = /not found|error/i.test(String(activeForecast?.geofence_coverage_note || ""));
  const exposed = real
    ? (geofenceUnavailable ? t("common.unavailable") : formatIntersections(activeForecast, horizon, t("spread.noIntersection")))
    : "-";
  const eti = formatEti(activeForecast?.eti, t("spread.undetermined"), real?.eta_minutes);
  const etiAvailable = String(activeForecast?.eti?.eti_status || "") === "bounded_interval" || finiteNumber(real?.eta_minutes) !== null;
  const wind = formatWind(activeForecast);
  const limitation = activeForecast?.limitations?.[0] || batchLimitations[0] || t("spread.etiNote");
  const activeZone = zones.find((zone) => zone.id === activeForecast?.incident_id);
  const activeCoord = (activeForecast?.origin_latitude != null && activeForecast?.origin_longitude != null)
    ? [Number(activeForecast.origin_latitude), Number(activeForecast.origin_longitude)] as [number, number]
    : (activeZone?.coordinate || geoJsonCentroid(real?.geometry) || detections[0]?.coordinate || null);

  return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.spread.eyebrow")} title={t("page.spread.title")} description="" />
    <div className="autopilot-actions">
      {p1Forecasts.length > 0 && <select value={selectedP1} onChange={(e)=>{ setSelectedP1(e.target.value); const f=p1Forecasts.find((x:any)=>x.incident_id===e.target.value); if(f) setForecast(f); }}><option value="">{t("common.selectIncident")}</option>{p1Forecasts.map((f:any)=><option key={f.incident_id} value={f.incident_id}>{String(f.incident_id).slice(-18)}</option>)}</select>}
      {loading && <span className="sample-tag">{t("common.updating")}</span>}
      {error && <span className="danger-text">{t("common.unavailable")}</span>}
      {activeForecast && !loading && <span className="sample-tag">{t("common.ready")}</span>}
    </div>
    <HorizonSelector value={horizon} onChange={setHorizon} />
    <div className="forecast-layout"><section className="panel forecast-panel"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon cyan-icon"><Navigation size={16} /></span><h2>{t("spread.directional")}</h2></div></div><span className="sample-tag">T+{horizon}H</span></div>
      <div className="spread-map-wrap"><MapPanel focus={activeCoord || focus} selectedDetection={selectedDetection} onDetectionSelect={onDetectionSelect} detections={detections} zones={zones} spreads={real ? [{ incident_id: String(activeForecast?.incident_id || selectedP1 || 'P2'), horizon_hours: Number(real.horizon_hours), geometry: real.geometry, scenario_area_km2: areaKm2 ?? undefined, status: String(real.status || '') }] : []} /></div>
      <div className="map-footer"><span><span className="legend-symbol legend-detection" />{t("evidence.satellite")}</span><span><span className="legend-symbol legend-priority" />{t("map.zonesP01")}</span><span><span className="legend-symbol legend-p2" />{t("evidence.prediction")}</span></div>
    </section>
    <aside className="forecast-side"><section className="panel forecast-result"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Activity size={16} /></span><h2>{t("spread.output")}</h2></div></div></div><div className="forecast-area"><strong>{area}</strong><span>kmÂ²</span></div><div className="forecast-stat"><span>{t("spread.intersection")}</span><b>{exposed}</b></div><div className="forecast-stat"><span>{t("spread.eti")}</span><b className={etiAvailable ? undefined : "unknown-state"}>{eti}</b></div><div className="forecast-stat"><span>{t("spread.modelStatus")}</span><b>{activeForecast?.status ? tStatus(String(activeForecast.status)) : (loading ? t("common.loading") : "-")}</b></div><div className="forecast-stat"><span>{t("evidence.source")}</span><b>{activeForecast?.module || t("evidence.predictionSource")}</b></div><div className="forecast-stat"><span>{t("evidence.forecastHorizon")}</span><b>{real ? `T+${Number(real.horizon_hours)} h` : "-"}</b></div><div className="forecast-stat"><span>{t("evidence.generatedAt")}</span><b>{activeForecast?.generated_at_utc || "-"}</b></div></section>
      <section className="panel forecast-inputs"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon blue-icon"><Database size={16} /></span><h2>{t("spread.inputs")}</h2></div></div></div>
        <div className="input-status-row"><span>{t("common.wind")}</span><b>{wind ?? (activeForecast ? t("spread.modelInput") : "-")}</b></div>
        <div className="input-status-row"><span>Grid (lat,lon)</span><b>{activeForecast?.weather_used?.grid_latitude != null ? `${Number(activeForecast.weather_used.grid_latitude).toFixed(3)}, ${Number(activeForecast.weather_used.grid_longitude).toFixed(3)}` : "-"}</b></div>
        <div className="input-status-row"><span>Distance incidentâ†’grid</span><b>{activeForecast?.weather_used?.distance_km != null ? `${Number(activeForecast.weather_used.distance_km).toFixed(2)} km` : "-"}</b></div>
        <div className="input-status-row"><span>Timestamp (grid)</span><b>{activeForecast?.weather_used?.timestamp_utc || "-"}</b></div>
        <div className="input-status-row"><span>Source</span><b>{activeForecast?.weather_used?.source_file || activeForecast?.weather_meta?.wind_match?.source_file || "-"}</b></div>
        <div className="input-status-row"><span>Row / Grid ID</span><b>{activeForecast?.weather_used?.source_row_number ? `row ${activeForecast.weather_used.source_row_number}` : "-"}{activeForecast?.weather_used?.grid_id ? ` / ${activeForecast.weather_used.grid_id}` : ""}</b></div>
        <div className="input-status-row"><span>Terrain slope</span><b>{activeForecast?.weather_used?.terrain_slope_deg != null ? `${Number(activeForecast.weather_used.terrain_slope_deg)} deg` : "-"}</b></div>
        <div className="input-status-row"><span>Fuel dryness</span><b>{activeForecast?.weather_used?.fuel_dryness_index != null ? `${Number(activeForecast.weather_used.fuel_dryness_index)}` : "-"}</b></div>
        <div className="input-status-row"><span>{t("common.origin")}</span><b>{activeCoord ? `${activeCoord[0].toFixed(3)}, ${activeCoord[1].toFixed(3)}` : "-"}</b></div>
        <div className="input-status-row"><span>{t("common.data")}</span><b>{activeForecast ? t("spread.dataP1P2") : "-"}</b></div>
        <div className="method-note" style={{marginTop:8}}><span>{limitation}</span></div>
        <div style={{fontSize:11, opacity:.75, marginTop:8}}>REAL OBSERVATION: P1/FIRMS coords. DERIVED: distance. MODEL OUTPUT: P2 polygon/area. ASSUMPTION: coefficients/direction convention. UNAVAILABLE: slope aspect, live weather.</div>
      </section>
      <section className="panel forecast-result"><div className="panel-heading"><div><div className="panel-title-row"><span className="panel-heading-icon red-icon"><AlertTriangle size={16} /></span><h2>{t("spread.geoAssoc")}</h2></div></div><span className="sample-tag">Real geometry</span></div>
        <div style={{fontSize:12, opacity:.8, marginBottom:8}}>{t("spread.geoAssocNote")}</div>
        {(association?.items || []).map((g:any) => {
          const cls = String(g.classification || "UNKNOWN");
          const key = `threat.${cls}`;
          const translated = t(key);
          const clsLabel = translated === key ? cls.replaceAll('_', ' ') : translated;
          return (
          <div key={g.zone_id} style={{padding:"8px 0", borderTop:"1px solid rgba(255,255,255,0.06)"}}>
            <div style={{display:"flex", justifyContent:"space-between", gap:8, alignItems:"center"}}><b>{g.name}</b><span className="sample-tag">{clsLabel}</span></div>
            <div style={{fontSize:12, opacity:.85}}>{g.zone_id} Â· {g.category} Â· {g.distance_km} km</div>
            <div style={{fontSize:12, opacity:.75}}>{g.why}</div>
          </div>);
        })}
        {!association?.items?.length && <div className="muted-empty">{t("common.unavailable")}</div>}
        {association?.observation_count != null && <div style={{fontSize:11, opacity:.7, marginTop:8}}>Incident {association.incident_id} Â· {association.observation_count} obs Â· forecast: {String(association.forecast_used)}</div>}
      </section>
    </aside></div>
  </div>;
}

