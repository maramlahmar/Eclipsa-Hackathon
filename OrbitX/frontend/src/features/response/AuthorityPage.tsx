import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BellRing,
  Info,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { toIncidentZone } from "../../components/map/incidentZones";
import { useI18n } from "../../i18n/I18nContext";
import { api } from "../../services/api";
import type { P1IncidentObservation, Priority } from "../../types";
import { AUTHORITY_DEFINITIONS } from "./authorityData";
import {
  buildGeographicContext,
  buildNotificationPreview,
  buildReport,
  enrichIncidentFromObservations,
  filterIncidents,
  getWilayaOptions,
  normalizeIncident,
  reportIdFor,
} from "./authorityEngine";
import { makeNotificationRecord, useAuthorityWorkflow } from "./authorityStore";
import type {
  AuthorityAssignment,
  AuthorityIncident,
  IncidentFilters,
  IncidentStatus,
  NotificationRecord,
} from "./authorityTypes";
import { assignAuthorities, loadWilayaBoundaries, resolveJurisdiction } from "./jurisdiction";
import { AuthorityNotificationCard } from "./AuthorityNotificationCard";
import { IncidentMap } from "./IncidentMap";
import { IncidentReportPreview } from "./IncidentReportPreview";
import { IncidentSelector } from "./IncidentSelector";
import { IncidentSummary } from "./IncidentSummary";
import { NotificationHistory } from "./NotificationHistory";
import { NotificationPreviewModal } from "./NotificationPreviewModal";
import "./authority.css";

const STATUS_OPTIONS: IncidentStatus[] = [
  "Detected",
  "Under Verification",
  "Confirmed",
  "False Positive",
  "Resolved",
];

const SEVERITY_OPTIONS: Priority[] = ["Critical", "High", "Medium", "Low"];

const DEFAULT_FILTERS: IncidentFilters = {
  status: "all",
  wilaya: "all",
  severity: "all",
  date: "",
};

export function AuthorityPage({ onOpenAlerts }: { onOpenAlerts?: () => void }) {
  const { t } = useI18n();
  const workflow = useAuthorityWorkflow();
  const [rawIncidents, setRawIncidents] = useState<any[]>([]);
  const [incidentsLoading, setIncidentsLoading] = useState(true);
  const [incidentsError, setIncidentsError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<IncidentFilters>(DEFAULT_FILTERS);
  const [observations, setObservations] = useState<P1IncidentObservation[]>([]);
  const [observationsLoading, setObservationsLoading] = useState(false);
  const [observationsError, setObservationsError] = useState<string | null>(null);
  const [geofences, setGeofences] = useState<any>(null);
  const [boundaries, setBoundaries] = useState<any[]>([]);
  const [boundaryError, setBoundaryError] = useState<string | null>(null);
  const [reportGeneratedAt, setReportGeneratedAt] = useState(
    new Date().toISOString(),
  );
  const [modalAuthorityId, setModalAuthorityId] = useState<
    AuthorityAssignment["definition"]["id"] | null
  >(null);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const loadIncidents = useCallback(async () => {
    setIncidentsLoading(true);
    setIncidentsError(null);
    try {
      let response = await api.p1Incidents(200);
      let items = Array.isArray(response?.items) ? response.items : [];
      if (!items.length) {
        await api.p1Run(1500);
        response = await api.p1Incidents(200);
        items = Array.isArray(response?.items) ? response.items : [];
      }
      setRawIncidents(items);
      setSelectedId((current) => {
        const ids = items.map((item: any) =>
          String(item?.incident_id || item?.id || ""),
        );
        if (current && ids.includes(current)) return current;
        return ids[0] || null;
      });
    } catch (error) {
      setIncidentsError(
        error instanceof Error ? error.message : String(error),
      );
    } finally {
      setIncidentsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadIncidents();
  }, [loadIncidents]);

  useEffect(() => {
    let active = true;
    api
      .geofences()
      .then((payload) => {
        if (active) setGeofences(payload);
      })
      .catch(() => {
        if (active) setGeofences(null);
      });
    loadWilayaBoundaries()
      .then((items) => {
        if (active) setBoundaries(items);
      })
      .catch((error) => {
        if (active) {
          setBoundaryError(
            error instanceof Error ? error.message : String(error),
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setObservations([]);
      setObservationsError(null);
      return;
    }
    let active = true;
    setObservationsLoading(true);
    setObservationsError(null);
    api
      .p1IncidentObservations(selectedId)
      .then((payload) => {
        if (!active) return;
        setObservations(
          Array.isArray(payload?.items) ? payload.items : [],
        );
      })
      .catch((error) => {
        if (!active) return;
        setObservations([]);
        setObservationsError(
          error instanceof Error ? error.message : String(error),
        );
      })
      .finally(() => {
        if (active) setObservationsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedId]);

  useEffect(() => {
    setReportGeneratedAt(new Date().toISOString());
    setModalAuthorityId(null);
    setSendError(null);
  }, [selectedId]);

  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(null), 5200);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  const incidents = useMemo<AuthorityIncident[]>(() => {
    return rawIncidents
      .map((raw): AuthorityIncident | null => {
        const id = String(raw?.incident_id || raw?.id || "");
        if (!id) return null;
        const base = normalizeIncident(raw, workflow.validationFor(id));
        const jurisdiction = resolveJurisdiction(base, boundaries, geofences);
        return {
          ...base,
          wilaya: jurisdiction.wilaya,
          commune: jurisdiction.commune,
          jurisdiction,
        };
      })
      .filter((incident): incident is AuthorityIncident => incident !== null);
  }, [
    rawIncidents,
    boundaries,
    geofences,
    workflow.validationFor,
  ]);

  const selectedBase = useMemo(
    () => incidents.find((incident) => incident.id === selectedId) || null,
    [incidents, selectedId],
  );

  const selectedIncident = useMemo(
    () =>
      selectedBase
        ? enrichIncidentFromObservations(selectedBase, observations)
        : null,
    [selectedBase, observations],
  );

  const selectedJurisdiction = selectedIncident?.jurisdiction || null;
  const zone = selectedIncident ? toIncidentZone(selectedIncident.raw) : null;

  const geographicContext = useMemo(
    () =>
      selectedIncident
        ? buildGeographicContext(selectedIncident, geofences)
        : null,
    [selectedIncident, geofences],
  );

  const report = useMemo(() => {
    if (!selectedIncident || !geographicContext) return null;
    return buildReport(
      selectedIncident,
      observations,
      reportIdFor(selectedIncident.id, reportGeneratedAt),
      reportGeneratedAt,
      geographicContext,
    );
  }, [
    selectedIncident,
    observations,
    reportGeneratedAt,
    geographicContext,
  ]);

  const assignments = useMemo(
    () =>
      selectedJurisdiction ? assignAuthorities(selectedJurisdiction) : [],
    [selectedJurisdiction],
  );

  const filteredIncidents = useMemo(
    () => filterIncidents(incidents, query, filters),
    [incidents, query, filters],
  );

  const wilayaOptions = useMemo(
    () => getWilayaOptions(incidents),
    [incidents],
  );

  const historyRecords = useMemo(
    () =>
      selectedId
        ? workflow.recordsForIncident(selectedId)
        : ([] as NotificationRecord[]),
    [selectedId, workflow.recordsForIncident],
  );

  const modalAssignment = useMemo(
    () =>
      assignments.find(
        (assignment) => assignment.definition.id === modalAuthorityId,
      ) || null,
    [assignments, modalAuthorityId],
  );

  const preview = useMemo(
    () =>
      report && modalAssignment && selectedIncident
        ? buildNotificationPreview(report, modalAssignment, selectedIncident, t)
        : null,
    [report, modalAssignment, selectedIncident, t],
  );

  function selectIncident(incident: AuthorityIncident) {
    setSelectedId(incident.id);
  }

  function handleValidation(status: IncidentStatus) {
    if (!selectedIncident) return;
    workflow.setValidation(selectedIncident.id, status);
    if (status !== "Confirmed") {
      setModalAuthorityId(null);
    }
    setToast(t("authorityV2.validationSaved"));
  }

  function openNotification(assignment: AuthorityAssignment) {
    setSendError(null);
    setModalAuthorityId(assignment.definition.id);
  }

  function addRecord(
    assignment: AuthorityAssignment,
    status: NotificationRecord["status"],
    note: string,
  ) {
    if (!selectedIncident || !report) return;
    workflow.addNotification(
      makeNotificationRecord({
        incidentId: selectedIncident.id,
        authority: assignment.definition,
        authorityName: t(assignment.definition.nameKey),
        reportId: report.reportId,
        status,
        channel: t("authorityV2.simulatedChannel"),
        note,
      }),
    );
  }

  function handleSend(simulateFailure: boolean) {
    if (!modalAssignment || !selectedIncident || !report) return;
    setSending(true);
    setSendError(null);
    window.setTimeout(() => {
      if (simulateFailure) {
        addRecord(
          modalAssignment,
          "Failed",
          t("authorityV2.simulatedFailureNote"),
        );
        setSendError(t("authorityV2.simulatedFailureError"));
      } else {
        addRecord(
          modalAssignment,
          "Sent",
          t("authorityV2.simulatedSuccessNote"),
        );
        setModalAuthorityId(null);
        setToast(
          t("authorityV2.notificationLogged").replace(
            "{authority}",
            t(modalAssignment.definition.nameKey),
          ),
        );
      }
      setSending(false);
    }, 650);
  }

  function handleAcknowledge(assignment: AuthorityAssignment) {
    addRecord(
      assignment,
      "Acknowledged",
      t("authorityV2.acknowledgementNote"),
    );
    setToast(
      t("authorityV2.acknowledgementLogged").replace(
        "{authority}",
        t(assignment.definition.nameKey),
      ),
    );
  }

  const noIncidentState = (
    <section className="panel authority-v2-empty-panel">
      <Info size={20} />
      <h2>{t("authorityV2.noIncidentSelected")}</h2>
      <p>{t("authorityV2.noIncidentSelectedDesc")}</p>
    </section>
  );

  return (
    <div className="page-content subpage-content authority-v2-page">
      <PageHeading
        eyebrow={t("authorityV2.eyebrow")}
        title={t("authorityV2.title")}
        description={t("authorityV2.description")}
        right={
          <div className="authority-v2-heading-actions">
            <span className="authority-v2-prototype-tag">
              <ShieldCheck size={13} />
              {t("authorityV2.prototype")}
            </span>
            {onOpenAlerts && <button type="button" className="secondary-button" onClick={onOpenAlerts}>{t("page.alerts.title")}</button>}
            <button
              type="button"
              className="secondary-button"
              onClick={() => void loadIncidents()}
              disabled={incidentsLoading}
            >
              <RefreshCw
                size={14}
                className={incidentsLoading ? "authority-v2-spin" : ""}
              />
              {t("authorityV2.refresh")}
            </button>
          </div>
        }
      />

      <div className="authority-v2-boundary">
        <AlertTriangle size={17} />
        <div>
          <b>{t("authorityV2.prototypeNoticeTitle")}</b>
          <span>{t("authorityV2.prototypeNotice")}</span>
        </div>
      </div>

      {boundaryError && (
        <div className="authority-v2-boundary authority-v2-boundary-error">
          <AlertTriangle size={17} />
          <div>
            <b>{t("authorityV2.boundaryLoadError")}</b>
            <span>{boundaryError}</span>
          </div>
        </div>
      )}

      <div className="authority-v2-top-grid">
        <IncidentSelector
          results={filteredIncidents}
          selectedId={selectedId}
          query={query}
          filters={filters}
          statusOptions={STATUS_OPTIONS}
          wilayaOptions={wilayaOptions}
          severityOptions={SEVERITY_OPTIONS}
          totalCount={filteredIncidents.length}
          loading={incidentsLoading}
          error={
            incidentsError
              ? `${t("authorityV2.loadError")} ${incidentsError}`
              : null
          }
          onQueryChange={setQuery}
          onFiltersChange={setFilters}
          onSelect={selectIncident}
          onRetry={() => void loadIncidents()}
        />
        {selectedIncident && selectedJurisdiction ? (
          <IncidentSummary
            incident={selectedIncident}
            jurisdiction={selectedJurisdiction}
            onValidation={handleValidation}
          />
        ) : (
          !incidentsLoading && noIncidentState
        )}
      </div>

      {selectedIncident && selectedJurisdiction && report ? (
        <div className="authority-v2-middle-grid">
          <IncidentMap
            incident={selectedIncident}
            zone={zone}
            geofences={geofences}
          />
          <IncidentReportPreview
            report={report}
            incident={selectedIncident}
            jurisdiction={selectedJurisdiction}
          />
        </div>
      ) : null}

      {observationsError && selectedIncident && (
        <div className="authority-v2-boundary authority-v2-boundary-error">
          <AlertTriangle size={17} />
          <div>
            <b>{t("authorityV2.observationLoadError")}</b>
            <span>{observationsError}</span>
          </div>
        </div>
      )}

      <section className="authority-v2-coordination">
        <div className="authority-v2-section-heading">
          <div>
            <span className="authority-v2-eyebrow">
              {t("authorityV2.coordinationEyebrow")}
            </span>
            <h2>{t("authorityV2.coordinationTitle")}</h2>
            <p>{t("authorityV2.coordinationDesc")}</p>
          </div>
          <div className="authority-v2-coordination-status">
            <BellRing size={15} />
            <span>
              {selectedIncident
                ? t("authorityV2.trackedIndependently")
                : t("authorityV2.noIncidentSelected")}
            </span>
          </div>
        </div>

        {selectedIncident && selectedJurisdiction ? (
          <div className="authority-v2-authority-grid">
            {AUTHORITY_DEFINITIONS.map((definition) => {
              const assignment =
                assignments.find(
                  (item) => item.definition.id === definition.id,
                ) || {
                  definition,
                  available: false,
                  jurisdictionLabel: null,
                  assignmentNoteKey: "authorityV2.assignmentUnavailable",
                };
              return (
                <AuthorityNotificationCard
                  key={definition.id}
                  assignment={assignment}
                  incident={selectedIncident}
                  notificationState={workflow.notificationStateFor(
                    selectedIncident.id,
                    definition.id,
                  )}
                  onNotify={() => openNotification(assignment)}
                  onAcknowledge={() => handleAcknowledge(assignment)}
                  onRetry={() => openNotification(assignment)}
                />
              );
            })}
          </div>
        ) : (
          <div className="authority-v2-empty-inline">
            {t("authorityV2.noIncidentSelectedDesc")}
          </div>
        )}
      </section>

      <NotificationHistory
        records={historyRecords}
        incidentId={selectedId}
      />

      {observationsLoading && selectedIncident && (
        <div className="authority-v2-loading-note">
          <RefreshCw size={14} className="authority-v2-spin" />
          {t("authorityV2.loadingObservations")}
        </div>
      )}

      <NotificationPreviewModal
        open={Boolean(modalAssignment)}
        assignment={modalAssignment}
        incident={selectedIncident}
        preview={preview}
        reportId={report?.reportId || null}
        sending={sending}
        error={sendError}
        onClose={() => {
          if (!sending) {
            setModalAuthorityId(null);
            setSendError(null);
          }
        }}
        onSend={handleSend}
      />

      {toast && (
        <div className="toast-message authority-v2-toast">
          <span>
            <ShieldCheck size={15} />
          </span>
          {toast}
        </div>
      )}
    </div>
  );
}
