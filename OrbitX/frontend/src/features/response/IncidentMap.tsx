import { MapPinned } from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import { MapPanel } from "../../components/map/MapPanel";
import { isValidCoordinate } from "../../components/map/incidentZones";
import type { IncidentZone } from "../../types";
import type { AuthorityIncident } from "./authorityTypes";

export function IncidentMap({
  incident,
  zone,
  geofences,
}: {
  incident: AuthorityIncident;
  zone: IncidentZone | null;
  geofences: any;
}) {
  const { t } = useI18n();
  const focus =
    incident.coordinate && isValidCoordinate(incident.coordinate)
      ? incident.coordinate
      : null;

  return (
    <section className="panel authority-v2-map-panel">
      <div className="panel-heading">
        <div>
          <div className="panel-title-row">
            <span className="panel-heading-icon cyan-icon">
              <MapPinned size={16} />
            </span>
            <h2>{t("authorityV2.locationOnMap")}</h2>
          </div>
          <p>{t("authorityV2.locationOnMapDesc")}</p>
        </div>
        <span className="sample-tag">{incident.id}</span>
      </div>
      {focus ? (
        <div className="authority-v2-map">
          <MapPanel
            focus={focus}
            selectedDetection={incident.id}
            onDetectionSelect={() => undefined}
            detections={[]}
            zones={zone ? [zone] : []}
            geofences={geofences}
          />
        </div>
      ) : (
        <div className="authority-v2-state">
          <MapPinned size={17} />
          <span>{t("authorityV2.coordinatesUnavailable")}</span>
        </div>
      )}
    </section>
  );
}
