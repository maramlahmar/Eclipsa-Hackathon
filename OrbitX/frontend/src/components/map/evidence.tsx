import { Fragment } from "react";
import { Clock3, Database, MapPin, Satellite } from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type { P2SpreadForecast } from "../../types";

export type EvidenceKind = "satellite" | "uav" | "prediction";

export function EvidenceBadge({ kind, label }: { kind: EvidenceKind; label?: string }) {
  const { t } = useI18n();
  const text = label || (kind === "satellite" ? t("evidence.satellite") : kind === "uav" ? t("evidence.uav") : t("evidence.prediction"));
  const cls = kind === "satellite" ? "evidence-satellite" : kind === "uav" ? "evidence-uav" : "evidence-prediction";
  return <span className={`evidence-badge ${cls}`}><span className="layer-dot" />{text}</span>;
}

export function SatelliteEvidenceRows({ rows, sourceLabel }: { rows: Array<[string, string]>; sourceLabel?: string }) {
  const { t } = useI18n();
  return (
    <div className="lf-evidence">
      <div className="lf-evidence-head">
        <Satellite size={13} />
        <span>{t("evidence.satelliteEvidence")}</span>
        <EvidenceBadge kind="satellite" label={sourceLabel || t("evidence.firms")} />
      </div>
      <div className="lf-evidence-grid">
        {rows.map(([key, value], index) => (
          <Fragment key={`${key}-${index}`}>
            <span>{key}</span>
            <span className="lf-evidence-value">{value}</span>
          </Fragment>
        ))}
      </div>
    </div>
  );
}

export function SatelliteEvidencePanel({
  source,
  sourceLabel,
  satellite,
  sourceDataset,
  sourceRow,
  observationId,
  acquiredAt,
  latitude,
  longitude,
  frpMw,
  confidence,
}: {
  source?: string;
  sourceLabel?: string;
  satellite?: string;
  sourceDataset?: string;
  sourceRow?: string;
  observationId?: string;
  acquiredAt?: string;
  latitude?: number | null;
  longitude?: number | null;
  frpMw?: number | null;
  confidence?: string;
}) {
  const { t, tStatus } = useI18n();
  const sourceName = sourceLabel || source || t("evidence.firms");
  const sourceDatasetName = sourceDataset || sourceName;
  const rows: Array<[string, string]> = [
    [t("evidence.source"), sourceName],
    [t("evidence.sourceDataset"), sourceDatasetName],
    [t("evidence.sourceRow"), sourceRow || "—"],
    [t("evidence.observationId"), observationId || "—"],
  ];
  if (satellite) rows.push([t("evidence.satellite"), satellite]);
  rows.push(
    [t("evidence.acquisition"), acquiredAt || "—"],
    [t("evidence.latitude"), latitude != null ? `${Number(latitude).toFixed(3)}° N` : "—"],
    [t("evidence.longitude"), longitude != null ? `${Number(longitude).toFixed(3)}° E` : "—"],
    [t("evidence.frp"), frpMw != null ? `${Number(frpMw).toFixed(1)} MW` : "—"],
    [t("evidence.confidence"), confidence ? tStatus(String(confidence)) : t("common.unavailable")],
  );
  return (
    <div className="lf-evidence">
      <div className="lf-evidence-head">
        <Satellite size={13} />
        <span>{t("evidence.satelliteEvidence")}</span>
        <EvidenceBadge kind="satellite" label={sourceName} />
      </div>
      <div className="lf-evidence-grid">
        {rows.map(([key, value], index) => (
          <Fragment key={`${key}-${index}`}>
            <span>{key}</span>
            <span className="lf-evidence-value">{value}</span>
          </Fragment>
        ))}
      </div>
    </div>
  );
}

export function UavEvidencePanel({
  source,
  missionId,
  incidentId,
  status,
  platform,
  captureAt,
  latitude,
  longitude,
  sensorSwathM,
  assessment,
}: {
  source?: string;
  missionId?: string;
  incidentId?: string;
  status?: string;
  platform?: string;
  captureAt?: string;
  latitude?: number | null;
  longitude?: number | null;
  sensorSwathM?: number | null;
  assessment?: any;
}) {
  const { t, tStatus } = useI18n();
  const sourceName = source || t("evidence.uavSource");
  const simulated = String(status || "").toUpperCase() === "SIMULATED";
  const rows: Array<[string, string]> = [
    [t("evidence.source"), sourceName],
    [t("evidence.missionId"), missionId || "—"],
    [t("evidence.incidentId"), incidentId || "—"],
    [t("evidence.platform"), platform || "—"],
    [t("evidence.captureTime"), captureAt || t("common.unavailable")],
    [t("evidence.coordinates"), latitude != null && longitude != null ? `${Number(latitude).toFixed(3)}° N, ${Number(longitude).toFixed(3)}° E` : t("common.unavailable")],
    [t("evidence.sensor"), sensorSwathM != null ? `${sensorSwathM} m` : t("common.unavailable")],
    [t("evidence.status"), status ? tStatus(String(status)) : t("common.unavailable")],
  ];
  if (assessment) {
    rows.push([t("evidence.missionAssessment"), assessment?.decision ? tStatus(String(assessment.decision)) : t("common.unavailable")]);
  }
  return (
    <div className="lf-evidence lf-evidence-uav">
      <div className="lf-evidence-head">
        <span className="lf-evidence-icon">U</span>
        <span>{t("evidence.uavEvidence")}</span>
        <EvidenceBadge kind="uav" label={t("evidence.simulated")} />
      </div>
      <div className="lf-evidence-grid">
        {rows.map(([key, value], index) => (
          <Fragment key={`${key}-${index}`}>
            <span>{key}</span>
            <span className="lf-evidence-value">{value}</span>
          </Fragment>
        ))}
      </div>
      <small className="lf-note">{t("evidence.uavSimulationNote")}</small>
    </div>
  );
}

export function PredictionEvidencePanel({ source, horizonHours, modelStatus, generatedAt, scenarioAreaKm2, sourceIncidentId, observationCount, status }: {
  source?: string;
  horizonHours?: number | null;
  modelStatus?: string;
  generatedAt?: string;
  scenarioAreaKm2?: number | null;
  sourceIncidentId?: string;
  observationCount?: number | null;
  status?: string;
}) {
  const { t } = useI18n();
  const sourceName = source || t("evidence.predictionSource");
  const rows: Array<[string, string]> = [
    [t("evidence.predictionSource"), sourceName],
    [t("evidence.forecastHorizon"), horizonHours != null ? `T+${Number(horizonHours)} h` : "—"],
    [t("evidence.modelStatus"), modelStatus || status || t("common.unavailable")],
    [t("evidence.generatedAt"), generatedAt || "—"],
    [t("map.scenarioArea"), scenarioAreaKm2 != null ? `${Number(scenarioAreaKm2).toFixed(1)} km²` : "—"],
    [t("evidence.sourceIncident"), sourceIncidentId || "—"],
    [t("evidence.sourceSatelliteObservations"), observationCount != null ? String(observationCount) : "—"],
  ];
  return (
    <div className="lf-evidence lf-evidence-prediction">
      <div className="lf-evidence-head">
        <span className="lf-evidence-icon">P</span>
        <span>{t("evidence.predictionEvidence")}</span>
        <EvidenceBadge kind="prediction" label={t("evidence.prediction")} />
      </div>
      <div className="lf-evidence-grid">
        {rows.map(([key, value], index) => (
          <Fragment key={`${key}-${index}`}>
            <span>{key}</span>
            <span className="lf-evidence-value">{value}</span>
          </Fragment>
        ))}
      </div>
      <small className="lf-note">{t("map.p2NotValidated")}</small>
    </div>
  );
}
