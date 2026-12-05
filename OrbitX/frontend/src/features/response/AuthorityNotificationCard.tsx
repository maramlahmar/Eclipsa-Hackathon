import {
  CheckCheck,
  Clock3,
  History,
  RefreshCw,
  Send,
  ShieldQuestion,
} from "lucide-react";
import type { CSSProperties } from "react";
import { useI18n } from "../../i18n/I18nContext";
import type {
  AuthorityAssignment,
  AuthorityIncident,
  AuthorityNotificationState,
} from "./authorityTypes";
import {
  AuthorityIcon,
  NotificationStatusBadge,
} from "./AuthorityBadges";
import { formatUtc } from "./authorityEngine";

function ineligibleReason(
  incident: AuthorityIncident,
  assignment: AuthorityAssignment,
  t: (key: string) => string,
): string | null {
  if (!assignment.available) {
    return t("authorityV2.assignmentUnavailable");
  }
  if (incident.status === "False Positive") {
    return t("authorityV2.falsePositiveBlocked");
  }
  if (incident.status === "Resolved") {
    return t("authorityV2.resolvedBlocked");
  }
  if (incident.status !== "Confirmed") {
    return t("authorityV2.confirmBeforeNotify");
  }
  return null;
}

export function AuthorityNotificationCard({
  assignment,
  incident,
  notificationState,
  onNotify,
  onAcknowledge,
  onRetry,
}: {
  assignment: AuthorityAssignment;
  incident: AuthorityIncident;
  notificationState: AuthorityNotificationState;
  onNotify: () => void;
  onAcknowledge: () => void;
  onRetry: () => void;
}) {
  const { t } = useI18n();
  const definition = assignment.definition;
  const blockedReason = ineligibleReason(incident, assignment, t);
  const eligible = !blockedReason;
  const status = notificationState.status;
  const style = {
    "--authority-accent": definition.accent,
  } as CSSProperties;

  const action = (() => {
    if (!eligible) {
      return (
        <button
          type="button"
          className="primary-button authority-v2-notify-button"
          disabled
          title={blockedReason || undefined}
        >
          <ShieldQuestion size={14} />
          {t(definition.buttonKey)}
        </button>
      );
    }
    if (status === "Failed") {
      return (
        <button
          type="button"
          className="primary-button authority-v2-notify-button"
          onClick={onRetry}
        >
          <RefreshCw size={14} />
          {t("authorityV2.retryNotification")}
        </button>
      );
    }
    if (status === "Sent") {
      return (
        <div className="authority-v2-card-actions">
          <button
            type="button"
            className="primary-button authority-v2-notify-button"
            onClick={onAcknowledge}
          >
            <CheckCheck size={14} />
            {t("authorityV2.recordAcknowledgement")}
          </button>
          <button
            type="button"
            className="authority-v2-link-button"
            onClick={onNotify}
          >
            <Send size={13} />
            {t("authorityV2.resend")}
          </button>
        </div>
      );
    }
    if (status === "Acknowledged") {
      return (
        <button
          type="button"
          className="primary-button authority-v2-notify-button"
          disabled
        >
          <CheckCheck size={14} />
          {t("authorityV2.acknowledged")}
        </button>
      );
    }
    return (
      <button
        type="button"
        className="primary-button authority-v2-notify-button"
        onClick={onNotify}
      >
        <Send size={14} />
        {t(definition.buttonKey)}
      </button>
    );
  })();

  return (
    <section className="authority-v2-authority-card" style={style}>
      <header>
        <AuthorityIcon definition={definition} size={20} />
        <div>
          <span className="authority-v2-authority-category">
            {t(definition.category === "Civil Protection"
              ? "authorityV2.categoryCivilProtection"
              : definition.category === "Forest Services"
                ? "authorityV2.categoryForestServices"
                : "authorityV2.categoryLocalAuthorities")}
          </span>
          <h3>{t(definition.nameKey)}</h3>
          <p>{t(definition.responsibilityKey)}</p>
        </div>
        <NotificationStatusBadge status={status} />
      </header>

      <div className="authority-v2-authority-body">
        <div className="authority-v2-assignment">
          <span>{t("authorityV2.assignment")}</span>
          <b>
            {assignment.available
              ? t("authorityV2.assignedByJurisdiction").replace(
                  "{jurisdiction}",
                  assignment.jurisdictionLabel || "",
                )
              : t("authorityV2.assignmentUnavailable")}
          </b>
          <small>{t("authorityV2.noNearestOfficeFallback")}</small>
        </div>

        <dl className="authority-v2-authority-facts">
          <div>
            <dt>{t("authorityV2.channel")}</dt>
            <dd>{t("authorityV2.simulatedChannel")}</dd>
          </div>
          <div>
            <dt>{t("authorityV2.lastNotification")}</dt>
            <dd>
              {notificationState.lastNotificationAt
                ? formatUtc(notificationState.lastNotificationAt)
                : t("authorityV2.neverNotified")}
            </dd>
          </div>
          <div>
            <dt>{t("authorityV2.historyCount")}</dt>
            <dd>
              <History size={13} />
              {notificationState.records.length}
            </dd>
          </div>
        </dl>

        {blockedReason && (
          <p className="authority-v2-blocked">
            <Clock3 size={13} />
            {blockedReason}
          </p>
        )}
        {!blockedReason && status === "Failed" && (
          <p className="authority-v2-blocked authority-v2-blocked-error">
            <Clock3 size={13} />
            {t("authorityV2.failedHint")}
          </p>
        )}
        {!blockedReason && status === "Sent" && (
          <p className="authority-v2-blocked authority-v2-blocked-success">
            <Clock3 size={13} />
            {t("authorityV2.sentHint")}
          </p>
        )}
      </div>

      <footer>{action}</footer>
    </section>
  );
}
