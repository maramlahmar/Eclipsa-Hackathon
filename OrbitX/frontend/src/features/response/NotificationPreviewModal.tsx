import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Send,
  ShieldAlert,
  X,
} from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type {
  AuthorityAssignment,
  AuthorityIncident,
  NotificationPreview,
} from "./authorityTypes";
import { AuthorityIcon } from "./AuthorityBadges";

export function NotificationPreviewModal({
  open,
  assignment,
  incident,
  preview,
  reportId,
  sending,
  error,
  onClose,
  onSend,
}: {
  open: boolean;
  assignment: AuthorityAssignment | null;
  incident: AuthorityIncident | null;
  preview: NotificationPreview | null;
  reportId: string | null;
  sending: boolean;
  error: string | null;
  onClose: () => void;
  onSend: (simulateFailure: boolean) => void;
}) {
  const { t } = useI18n();
  const [confirmed, setConfirmed] = useState(false);
  const [simulateFailure, setSimulateFailure] = useState(false);

  useEffect(() => {
    if (open) {
      setConfirmed(false);
      setSimulateFailure(false);
    }
  }, [open, assignment?.definition.id]);

  if (!open || !assignment || !incident || !preview) return null;

  return (
    <div
      className="modal-backdrop authority-v2-modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !sending) onClose();
      }}
    >
      <div
        className="authority-v2-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="authority-v2-modal-title"
      >
        <header className="authority-v2-modal-header">
          <AuthorityIcon definition={assignment.definition} size={20} />
          <div>
            <span className="authority-v2-eyebrow">
              {t("authorityV2.notificationPreview")}
            </span>
            <h2 id="authority-v2-modal-title">
              {t(assignment.definition.nameKey)}
            </h2>
            <p>
              {incident.id} · {reportId || t("authorityV2.notAvailable")}
            </p>
          </div>
          <button
            type="button"
            className="authority-v2-modal-close"
            onClick={onClose}
            disabled={sending}
            aria-label={t("authorityV2.close")}
          >
            <X size={16} />
          </button>
        </header>

        <div className="authority-v2-modal-body">
          <div className="authority-v2-simulation-banner">
            <ShieldAlert size={16} />
            <span>{t("authorityV2.prototypeNoLiveAccount")}</span>
          </div>
          <p className="authority-v2-modal-intro">{t(preview.introKey)}</p>

          {preview.sections.map((section) => (
            <section
              className="authority-v2-preview-section"
              key={section.titleKey}
            >
              <h3>{t(section.titleKey)}</h3>
              <dl>
                {section.fields.map((field) => (
                  <div key={`${section.titleKey}-${field.labelKey}`}>
                    <dt>{t(field.labelKey)}</dt>
                    <dd>{field.value}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}

          <div className="authority-v2-preview-warnings">
            <AlertTriangle size={15} />
            <ul>
              {preview.warningKeys.map((key) => (
                <li key={key}>{t(key)}</li>
              ))}
            </ul>
          </div>

          <label className="authority-v2-check">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => setConfirmed(event.target.checked)}
              disabled={sending}
            />
            <span>{t("authorityV2.reviewConfirmation")}</span>
          </label>
          <label className="authority-v2-check authority-v2-check-test">
            <input
              type="checkbox"
              checked={simulateFailure}
              onChange={(event) => setSimulateFailure(event.target.checked)}
              disabled={sending}
            />
            <span>{t("authorityV2.simulateFailure")}</span>
          </label>

          {error && (
            <div className="authority-v2-send-error">
              <AlertTriangle size={15} />
              {error}
            </div>
          )}

        </div>

        <footer className="authority-v2-modal-footer">
          <button
            type="button"
            className="secondary-button"
            onClick={onClose}
            disabled={sending}
          >
            {t("authorityV2.cancel")}
          </button>
          <button
            type="button"
            className="primary-button"
            onClick={() => onSend(simulateFailure)}
            disabled={!confirmed || sending}
          >
            {sending ? (
              <>{t("authorityV2.sending")}</>
            ) : (
              <>
                <Send size={14} />
                {t("authorityV2.confirmSend")}
              </>
            )}
          </button>
        </footer>
      </div>
    </div>
  );
}
