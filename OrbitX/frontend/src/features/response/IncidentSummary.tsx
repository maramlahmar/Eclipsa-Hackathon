import {
  CheckCircle2,
  CircleHelp,
  MapPin,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type {
  AuthorityIncident,
  IncidentStatus,
  JurisdictionResolution,
} from "./authorityTypes";
import { IncidentStatusBadge } from "./AuthorityBadges";
import {
  coordinateText,
  formatCoordinate,
  formatUtc,
} from "./authorityEngine";

export function IncidentSummary({
  incident,
  jurisdiction,
  onValidation,
}: {
  incident: AuthorityIncident;
  jurisdiction: JurisdictionResolution;
  onValidation: (status: IncidentStatus) => void;
}) {
  const { t, tStatus } = useI18n();
  const canConfirm =
    incident.status === "Detected" || incident.status === "Under Verification";
  const canVerify = incident.status === "Detected";
  const canFalsePositive =
    incident.status === "Detected" ||
    incident.status === "Under Verification" ||
    incident.status === "Confirmed";
  const canResolve = incident.status === "Confirmed";
  const canReopen =
    incident.status === "False Positive" || incident.status === "Resolved";

  return (
    <section className="panel authority-v2-summary">
      <div className="panel-heading">
        <div>
          <div className="panel-title-row">
            <span className="panel-heading-icon blue-icon">
              <ShieldCheck size={16} />
            </span>
            <h2>{t("authorityV2.incidentSummary")}</h2>
          </div>
          <p>{t("authorityV2.incidentSummaryDesc")}</p>
        </div>
        <IncidentStatusBadge status={incident.status} />
      </div>

      <div className="authority-v2-summary-grid">
        <div className="authority-v2-summary-block">
          <h3>{t("authorityV2.identification")}</h3>
          <dl className="authority-v2-facts">
            <div>
              <dt>{t("authorityV2.incidentId")}</dt>
              <dd>{incident.id}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.detectionTimestamp")}</dt>
              <dd>{formatUtc(incident.detectedAt)}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.validationStatus")}</dt>
              <dd>{tStatus(incident.status)}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.satelliteSource")}</dt>
              <dd>{incident.satellite || t("authorityV2.notAvailable")}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.detectionConfidence")}</dt>
              <dd>{incident.confidence || t("authorityV2.notAvailable")}</dd>
            </div>
          </dl>
        </div>

        <div className="authority-v2-summary-block">
          <h3>{t("authorityV2.geographicInfo")}</h3>
          <dl className="authority-v2-facts">
            <div>
              <dt>{t("authorityV2.latitude")}</dt>
              <dd>{formatCoordinate(incident.latitude)}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.longitude")}</dt>
              <dd>{formatCoordinate(incident.longitude)}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.gpsCoordinates")}</dt>
              <dd>{coordinateText(incident) || t("authorityV2.notAvailable")}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.wilaya")}</dt>
              <dd>{jurisdiction.wilaya || t("authorityV2.notAvailable")}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.commune")}</dt>
              <dd>{jurisdiction.commune || t("authorityV2.notAvailable")}</dd>
            </div>
          </dl>
          <div
            className={
              "authority-v2-jurisdiction " +
              (jurisdiction.status === "unavailable"
                ? "authority-v2-jurisdiction-unavailable"
                : "authority-v2-jurisdiction-resolved")
            }
          >
            <MapPin size={14} />
            <span>
              {jurisdiction.status === "unavailable"
                ? t("authorityV2.jurisdictionUnavailable")
                : t("authorityV2.jurisdictionResolved")}
              {" · "}
              {t(jurisdiction.noteKey)}
            </span>
          </div>
        </div>
      </div>

      <div className="authority-v2-validation">
        <div className="authority-v2-validation-copy">
          <b>{t("authorityV2.localValidation")}</b>
          <p>{t("authorityV2.validationStoredLocally")}</p>
        </div>
        <div className="authority-v2-validation-actions">
          {canVerify && (
            <button
              type="button"
              className="secondary-button"
              onClick={() => onValidation("Under Verification")}
            >
              <CircleHelp size={14} />
              {t("authorityV2.startVerification")}
            </button>
          )}
          {canConfirm && (
            <button
              type="button"
              className="primary-button"
              onClick={() => onValidation("Confirmed")}
            >
              <CheckCircle2 size={14} />
              {t("authorityV2.confirmIncident")}
            </button>
          )}
          {canFalsePositive && (
            <button
              type="button"
              className="authority-v2-danger-button"
              onClick={() => onValidation("False Positive")}
            >
              <XCircle size={14} />
              {t("authorityV2.markFalsePositive")}
            </button>
          )}
          {canResolve && (
            <button
              type="button"
              className="secondary-button"
              onClick={() => onValidation("Resolved")}
            >
              <ShieldAlert size={14} />
              {t("authorityV2.markResolved")}
            </button>
          )}
          {canReopen && (
            <button
              type="button"
              className="secondary-button"
              onClick={() => onValidation("Under Verification")}
            >
              <RotateCcw size={14} />
              {t("authorityV2.reopenVerification")}
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
