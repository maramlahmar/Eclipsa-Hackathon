import { History, Inbox } from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type { NotificationRecord } from "./authorityTypes";
import { NotificationStatusBadge } from "./AuthorityBadges";
import { formatUtc } from "./authorityEngine";

export function NotificationHistory({
  records,
  incidentId,
}: {
  records: NotificationRecord[];
  incidentId: string | null;
}) {
  const { t } = useI18n();

  return (
    <section className="panel authority-v2-history">
      <div className="panel-heading">
        <div>
          <div className="panel-title-row">
            <span className="panel-heading-icon blue-icon">
              <History size={16} />
            </span>
            <h2>{t("authorityV2.notificationHistory")}</h2>
          </div>
          <p>{t("authorityV2.notificationHistoryDesc")}</p>
        </div>
        <span className="table-count">
          {records.length}{" "}
          {records.length === 1
            ? t("authorityV2.record")
            : t("authorityV2.records")}
        </span>
      </div>

      {!records.length ? (
        <div className="authority-v2-state">
          <Inbox size={17} />
          <span>
            {incidentId
              ? t("authorityV2.noNotifications")
              : t("authorityV2.selectIncidentForHistory")}
          </span>
        </div>
      ) : (
        <div className="authority-v2-history-list">
          {records.map((record) => (
            <div className="authority-v2-history-row" key={record.id}>
              <div className="authority-v2-history-main">
                <strong>{record.authorityName}</strong>
                <span>{record.reportId}</span>
              </div>
              <NotificationStatusBadge status={record.status} />
              <div className="authority-v2-history-time">
                <span>{formatUtc(record.timestamp)}</span>
                <small>{record.channel}</small>
              </div>
              {record.note && (
                <p className="authority-v2-history-note">{record.note}</p>
              )}
            </div>
          ))}
        </div>
      )}
      <p className="authority-v2-report-note">
        {t("authorityV2.historyStoredLocally")}
      </p>
    </section>
  );
}
