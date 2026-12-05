import {
  Building2,
  MapPin,
  Route,
  Trees,
  TriangleAlert,
  Users,
} from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type { ContextFeature, GeographicContext } from "./authorityTypes";
import { formatNumber } from "./authorityEngine";

const CATEGORY_KEYS: Record<string, string> = {
  Forest: "authorityV2.categoryForest",
  Hospital_Town: "authorityV2.categoryHospitalTown",
};

function ContextList({
  items,
  emptyKey,
  t,
}: {
  items: ContextFeature[];
  emptyKey: string;
  t: (key: string) => string;
}) {
  if (!items.length) return <span className="authority-v2-muted">{t(emptyKey)}</span>;
  return (
    <ul className="authority-v2-context-list">
      {items.map((item) => (
        <li key={`${item.id}-${item.distanceKm}`}>
          <span>{item.name}</span>
          <small>
            {CATEGORY_KEYS[item.category]
              ? t(CATEGORY_KEYS[item.category])
              : item.category}{" "}
            · {formatNumber(item.distanceKm, 1)} km
          </small>
        </li>
      ))}
    </ul>
  );
}

export function GeographicImpact({ data }: { data: GeographicContext }) {
  const { t } = useI18n();

  return (
    <section className="authority-v2-report-section">
      <h3>{t("authorityV2.geographicImpact")}</h3>
      <div className="authority-v2-impact-split">
        <div className="authority-v2-impact-block authority-v2-impact-affected">
          <span className="authority-v2-impact-label">
            <TriangleAlert size={14} />
            {t("authorityV2.affectedArea")}
          </span>
          <b>
            {data.affectedAreaHa != null
              ? `${formatNumber(data.affectedAreaHa, 1)} ha`
              : t("authorityV2.notAvailable")}
          </b>
          <p>{t("authorityV2.affectedAreaNote")}</p>
        </div>
        <div className="authority-v2-impact-block authority-v2-impact-threatened">
          <span className="authority-v2-impact-label">
            <MapPin size={14} />
            {t("authorityV2.potentiallyThreatenedAreas")}
          </span>
          <ContextList
            items={data.threatenedAreas}
            emptyKey="authorityV2.noThreatenedAreas"
            t={t}
          />
          <p>{t("authorityV2.threatenedProximityNote")}</p>
        </div>
      </div>

      <div className="authority-v2-context-grid">
        <div>
          <h4>
            <Trees size={14} />
            {t("authorityV2.nearbyForests")}
          </h4>
          <ContextList
            items={data.nearbyForests}
            emptyKey="authorityV2.noMappedForest"
            t={t}
          />
        </div>
        <div>
          <h4>
            <Building2 size={14} />
            {t("authorityV2.nearbySettlements")}
          </h4>
          <ContextList
            items={data.nearbySettlements}
            emptyKey="authorityV2.noMappedSettlement"
            t={t}
          />
        </div>
        <div>
          <h4>
            <Route size={14} />
            {t("authorityV2.nearbyRoads")}
          </h4>
          <ContextList
            items={data.nearbyRoads}
            emptyKey="authorityV2.roadsUnavailable"
            t={t}
          />
        </div>
        <div>
          <h4>
            <Users size={14} />
            {t("authorityV2.criticalInfrastructure")}
          </h4>
          <ContextList
            items={data.criticalInfrastructure}
            emptyKey="authorityV2.noMappedInfrastructure"
            t={t}
          />
        </div>
      </div>

      <dl className="authority-v2-inline-facts">
        <div>
          <dt>{t("authorityV2.populationAtRisk")}</dt>
          <dd>
            {data.populationAtRisk != null
              ? formatNumber(data.populationAtRisk, 0)
              : t("authorityV2.populationUnavailable")}
          </dd>
        </div>
      </dl>
      <p className="authority-v2-report-note">
        {t("authorityV2.geofenceContextIncomplete")}
      </p>
    </section>
  );
}
