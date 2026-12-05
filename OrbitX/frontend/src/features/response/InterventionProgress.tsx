import { ClipboardCheck, Clock3, ShieldQuestion } from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type { InterventionProgress as InterventionProgressData } from "./authorityTypes";
import { formatNumber, formatUtc } from "./authorityEngine";

export function InterventionProgress({
  data,
}: {
  data: InterventionProgressData;
}) {
  const { t } = useI18n();
  const unavailable = t("authorityV2.notAvailable");

  return (
    <section className="authority-v2-report-section">
      <h3>{t("authorityV2.interventionProgress")}</h3>
      <div className="authority-v2-intervention-grid">
        <div>
          <span>
            <ClipboardCheck size={14} />
            {t("authorityV2.treatedArea")}
          </span>
          <b>
            {data.treatedAreaHa != null
              ? `${formatNumber(data.treatedAreaHa, 1)} ha`
              : t("authorityV2.noInterventionUpdate")}
          </b>
        </div>
        <div>
          <span>
            <ClipboardCheck size={14} />
            {t("authorityV2.underInterventionArea")}
          </span>
          <b>
            {data.underInterventionAreaHa != null
              ? `${formatNumber(data.underInterventionAreaHa, 1)} ha`
              : t("authorityV2.noInterventionUpdate")}
          </b>
        </div>
        <div>
          <span>
            <ShieldQuestion size={14} />
            {t("authorityV2.awaitingInterventionArea")}
          </span>
          <b>
            {data.awaitingInterventionAreaHa != null
              ? `${formatNumber(data.awaitingInterventionAreaHa, 1)} ha`
              : t("authorityV2.noInterventionUpdate")}
          </b>
        </div>
        <div>
          <span>
            <Clock3 size={14} />
            {t("authorityV2.lastInterventionUpdate")}
          </span>
          <b>
            {data.lastUpdate
              ? formatUtc(data.lastUpdate)
              : t("authorityV2.noInterventionUpdate")}
          </b>
        </div>
      </div>
      <dl className="authority-v2-inline-facts">
        <div>
          <dt>{t("authorityV2.interventionStatus")}</dt>
          <dd>{data.status || unavailable}</dd>
        </div>
      </dl>
      <p className="authority-v2-report-note">{t(data.noteKey)}</p>
      <p className="authority-v2-report-note">
        {t("authorityV2.noAssumptionTreated")}
      </p>
    </section>
  );
}
