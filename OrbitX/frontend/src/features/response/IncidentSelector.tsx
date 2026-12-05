import {
  AlertCircle,
  Clock3,
  MapPin,
  RotateCcw,
  Search,
  X,
} from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type { Priority } from "../../types";
import type {
  AuthorityIncident,
  IncidentFilters,
  IncidentStatus,
} from "./authorityTypes";
import { IncidentStatusBadge } from "./AuthorityBadges";
import { coordinateText, formatUtc } from "./authorityEngine";

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function HighlightText({
  text,
  query,
}: {
  text: string;
  query: string;
}) {
  const needle = query.trim();
  if (!needle) return <>{text}</>;
  const parts = text.split(new RegExp(`(${escapeRegExp(needle)})`, "gi"));
  return (
    <>
      {parts.map((part, index) =>
        part.toLowerCase() === needle.toLowerCase() ? (
          <mark className="authority-v2-highlight" key={`${part}-${index}`}>
            {part}
          </mark>
        ) : (
          <span key={`${part}-${index}`}>{part}</span>
        ),
      )}
    </>
  );
}

export function IncidentSelector({
  results,
  selectedId,
  query,
  filters,
  statusOptions,
  wilayaOptions,
  severityOptions,
  totalCount,
  loading,
  error,
  onQueryChange,
  onFiltersChange,
  onSelect,
  onRetry,
}: {
  results: AuthorityIncident[];
  selectedId: string | null;
  query: string;
  filters: IncidentFilters;
  statusOptions: IncidentStatus[];
  wilayaOptions: string[];
  severityOptions: Priority[];
  totalCount: number;
  loading: boolean;
  error: string | null;
  onQueryChange: (value: string) => void;
  onFiltersChange: (filters: IncidentFilters) => void;
  onSelect: (incident: AuthorityIncident) => void;
  onRetry: () => void;
}) {
  const { t, tStatus } = useI18n();
  const hasFilters =
    Boolean(query.trim()) ||
    filters.status !== "all" ||
    filters.wilaya !== "all" ||
    filters.severity !== "all" ||
    Boolean(filters.date);
  const selectedOutsideResults =
    Boolean(selectedId) && !results.some((incident) => incident.id === selectedId);

  const reset = () => {
    onQueryChange("");
    onFiltersChange({
      status: "all",
      wilaya: "all",
      severity: "all",
      date: "",
    });
  };

  return (
    <section className="panel authority-v2-selector">
      <div className="panel-heading">
        <div>
          <div className="panel-title-row">
            <span className="panel-heading-icon orange-icon">
              <Search size={16} />
            </span>
            <h2>{t("authorityV2.incidentSelection")}</h2>
          </div>
          <p>{t("authorityV2.incidentSelectionDesc")}</p>
        </div>
        <span className="table-count">
          {totalCount}{" "}
          {totalCount === 1
            ? t("authorityV2.matchingIncident")
            : t("authorityV2.matchingIncidents")}
        </span>
      </div>

      <div className="authority-v2-search">
        <Search size={16} aria-hidden="true" />
        <input
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder={t("authorityV2.searchPlaceholder")}
          aria-label={t("authorityV2.searchPlaceholder")}
          type="search"
        />
        {query && (
          <button
            type="button"
            className="authority-v2-search-clear"
            onClick={() => onQueryChange("")}
            aria-label={t("authorityV2.clearSearch")}
            title={t("authorityV2.clearSearch")}
          >
            <X size={14} />
          </button>
        )}
      </div>

      <div className="authority-v2-filter-grid">
        <label>
          <span>{t("authorityV2.filterStatus")}</span>
          <select
            value={filters.status}
            onChange={(event) =>
              onFiltersChange({
                ...filters,
                status: event.target.value as IncidentFilters["status"],
              })
            }
          >
            <option value="all">{t("authorityV2.allStatuses")}</option>
            {statusOptions.map((status) => (
              <option value={status} key={status}>
                {tStatus(status)}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>{t("authorityV2.wilaya")}</span>
          <select
            value={filters.wilaya}
            onChange={(event) =>
              onFiltersChange({ ...filters, wilaya: event.target.value })
            }
            disabled={!wilayaOptions.length}
          >
            <option value="all">
              {wilayaOptions.length
                ? t("authorityV2.allWilayas")
                : t("authorityV2.wilayaUnavailable")}
            </option>
            {wilayaOptions.map((wilaya) => (
              <option value={wilaya} key={wilaya}>
                {wilaya}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>{t("authorityV2.severity")}</span>
          <select
            value={filters.severity}
            onChange={(event) =>
              onFiltersChange({
                ...filters,
                severity: event.target.value as IncidentFilters["severity"],
              })
            }
          >
            <option value="all">{t("authorityV2.allSeverities")}</option>
            {severityOptions.map((severity) => (
              <option value={severity} key={severity}>
                {tStatus(severity)}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>{t("authorityV2.detectionDate")}</span>
          <input
            type="date"
            value={filters.date}
            onChange={(event) =>
              onFiltersChange({ ...filters, date: event.target.value })
            }
          />
        </label>
      </div>

      {hasFilters && (
        <button type="button" className="authority-v2-reset" onClick={reset}>
          <RotateCcw size={13} />
          {t("authorityV2.resetFilters")}
        </button>
      )}

      <div className="authority-v2-result-list">
        {loading && (
          <div className="authority-v2-state">
            <Clock3 size={16} />
            <span>{t("common.loading")}</span>
          </div>
        )}
        {!loading && error && (
          <div className="authority-v2-state authority-v2-state-error">
            <AlertCircle size={17} />
            <span>{error}</span>
            <button type="button" className="secondary-button" onClick={onRetry}>
              {t("authorityV2.retry")}
            </button>
          </div>
        )}
        {!loading && !error && results.length === 0 && (
          <div className="authority-v2-state">
            <Search size={17} />
            <span>{t("authorityV2.noIncidentsFound")}</span>
          </div>
        )}
        {!loading &&
          !error &&
          results.map((incident) => {
            const coordinate =
              coordinateText(incident) || t("authorityV2.notAvailable");
            return (
              <button
                type="button"
                key={incident.id}
                className={
                  "authority-v2-result " +
                  (selectedId === incident.id ? "authority-v2-result-active" : "")
                }
                onClick={() => onSelect(incident)}
                aria-pressed={selectedId === incident.id}
              >
                <div className="authority-v2-result-top">
                  <span className="authority-v2-result-id">
                    <HighlightText text={incident.id} query={query} />
                  </span>
                  <span
                    className={
                      "priority-badge priority-" +
                      incident.priority.toLowerCase()
                    }
                  >
                    <span className="priority-dot" />
                    {tStatus(incident.priority)}
                  </span>
                </div>
                <strong>
                  <HighlightText text={incident.name} query={query} />
                </strong>
                <div className="authority-v2-result-meta">
                  <span>
                    <MapPin size={12} />
                    <HighlightText
                      text={[incident.wilaya, incident.commune]
                        .filter(Boolean)
                        .join(" / ") || t("authorityV2.notAvailable")}
                      query={query}
                    />
                  </span>
                  <span>
                    <Clock3 size={12} />
                    {formatUtc(incident.detectedAt)}
                  </span>
                </div>
                <div className="authority-v2-result-meta">
                  <span>
                    <HighlightText text={coordinate} query={query} />
                  </span>
                  <span>
                    {incident.hotspotCount} {t("authorityV2.hotspots")}
                  </span>
                </div>
                <div className="authority-v2-result-foot">
                  <IncidentStatusBadge status={incident.status} />
                  <span>{tStatus(incident.priority)}</span>
                </div>
              </button>
            );
          })}
      </div>

      {selectedOutsideResults && (
        <div className="authority-v2-selection-note">
          {t("authorityV2.selectedOutsideFilter")}
        </div>
      )}
    </section>
  );
}
