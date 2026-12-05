import type { ReactNode } from "react";
import { Activity, Flame, Gauge, Radio, Ruler, Wind } from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type { IncidentReport } from "./authorityTypes";
import { formatNumber, formatUtc } from "./authorityEngine";

function Metric({
  icon,
  label,
  value,
  note,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className="authority-v2-metric">
      <span className="authority-v2-metric-icon">{icon}</span>
      <span>{label}</span>
      <b>{value}</b>
      {note && <small>{note}</small>}
    </div>
  );
}

export function FireCharacteristics({ report }: { report: IncidentReport }) {
  const { t } = useI18n();
  const propagation = report.fire.propagation;
  const speed =
    propagation.status === "available" && propagation.speedKmh != null
      ? `${formatNumber(propagation.speedKmh, 2)} km/h`
      : t("authorityV2.insufficientTemporal");
  const direction =
    propagation.status === "available"
      ? propagation.direction === "Stationary"
        ? t("authorityV2.stationary")
        : `${
            propagation.direction || t("authorityV2.notAvailable")
          }${
            propagation.bearingDeg != null
              ? ` (${formatNumber(propagation.bearingDeg, 0)}°)`
              : ""
          }`
      : t("authorityV2.insufficientTemporal");

  return (
    <section className="authority-v2-report-section">
      <h3>{t("authorityV2.fireCharacteristics")}</h3>
      <div className="authority-v2-metrics">
        <Metric
          icon={<Ruler size={15} />}
          label={t("authorityV2.estimatedFireArea")}
          value={
            report.fire.estimatedAreaHa != null
              ? `${formatNumber(report.fire.estimatedAreaHa, 1)} ha`
              : t("authorityV2.notAvailable")
          }
          note={t("authorityV2.affectedAreaNote")}
        />
        <Metric
          icon={<Flame size={15} />}
          label={t("authorityV2.frp")}
          value={
            report.fire.frpMw != null
              ? `${formatNumber(report.fire.frpMw, 1)} MW`
              : t("authorityV2.notAvailable")
          }
          note={t("authorityV2.frpNotArea")}
        />
        <Metric
          icon={<Radio size={15} />}
          label={t("authorityV2.detectionConfidence")}
          value={report.fire.confidence || t("authorityV2.notAvailable")}
        />
        <Metric
          icon={<Activity size={15} />}
          label={t("authorityV2.associatedHotspots")}
          value={String(report.fire.hotspotCount)}
          note={t("authorityV2.hotspotNotPerimeter")}
        />
        <Metric
          icon={<Gauge size={15} />}
          label={t("authorityV2.propagationSpeed")}
          value={speed}
          note={t(propagation.methodNoteKey)}
        />
        <Metric
          icon={<Wind size={15} />}
          label={t("authorityV2.propagationDirection")}
          value={direction}
          note={
            propagation.status === "available"
              ? t("authorityV2.propagationMethod")
              : t("authorityV2.propagationInsufficient")
          }
        />
      </div>
      <dl className="authority-v2-inline-facts">
        <div>
          <dt>{t("authorityV2.lastObservation")}</dt>
          <dd>{formatUtc(report.fire.lastObservationAt)}</dd>
        </div>
        <div>
          <dt>{t("authorityV2.propagationWindow")}</dt>
          <dd>
            {propagation.windowHours != null
              ? `${formatNumber(propagation.windowHours, 1)} h`
              : t("authorityV2.notAvailable")}
          </dd>
        </div>
      </dl>
    </section>
  );
}
