import { FileText, Info, MapPinned } from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type {
  AuthorityIncident,
  IncidentReport,
  JurisdictionResolution,
} from "./authorityTypes";
import { formatUtc } from "./authorityEngine";
import { FireCharacteristics } from "./FireCharacteristics";
import { GeographicImpact } from "./GeographicImpact";
import { InterventionProgress } from "./InterventionProgress";

export function IncidentReportPreview({
  report,
  incident,
  jurisdiction,
}: {
  report: IncidentReport;
  incident: AuthorityIncident;
  jurisdiction: JurisdictionResolution;
}) {
  const { t } = useI18n();

  return (
    <section className="panel authority-v2-report">
      <div className="panel-heading">
        <div>
          <div className="panel-title-row">
            <span className="panel-heading-icon orange-icon">
              <FileText size={16} />
            </span>
            <h2>{t("authorityV2.report")}</h2>
          </div>
          <p>{t("authorityV2.reportDesc")}</p>
        </div>
        <span className="sample-tag">{report.reportId}</span>
      </div>

      <article className="authority-v2-report-body">
        <header className="authority-v2-report-header">
          <div>
            <span className="authority-v2-eyebrow">
              {t("authorityV2.reportMetadata")}
            </span>
            <h3>{incident.name}</h3>
            <p>
              <MapPinned size={13} />
              {[jurisdiction.wilaya, jurisdiction.commune]
                .filter(Boolean)
                .join(" / ") || t("authorityV2.jurisdictionUnavailable")}
            </p>
          </div>
          <dl className="authority-v2-report-meta">
            <div>
              <dt>{t("authorityV2.reportId")}</dt>
              <dd>{report.reportId}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.incidentId")}</dt>
              <dd>{report.incidentId}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.generatedAt")}</dt>
              <dd>{formatUtc(report.generatedAt)}</dd>
            </div>
            <div>
              <dt>{t("authorityV2.lastDataUpdate")}</dt>
              <dd>{formatUtc(report.lastDataUpdate)}</dd>
            </div>
          </dl>
        </header>

        <FireCharacteristics report={report} />
        <GeographicImpact data={report.geographic} />
        <InterventionProgress data={report.intervention} />

        <section className="authority-v2-report-section authority-v2-report-sources">
          <h3>{t("authorityV2.dataSources")}</h3>
          <ul>
            {report.dataSources.map((source) => (
              <li key={source}>{source}</li>
            ))}
          </ul>
          <p className="authority-v2-report-note">
            <Info size={13} />
            {t("authorityV2.reportDisclaimer")}
          </p>
        </section>
      </article>
    </section>
  );
}
