import {
  Building2,
  CheckCircle2,
  Clock3,
  Send,
  ShieldAlert,
  Trees,
  TriangleAlert,
} from "lucide-react";
import { useI18n } from "../../i18n/I18nContext";
import type {
  AuthorityDefinition,
  IncidentStatus,
  NotificationStatus,
} from "./authorityTypes";

function slug(value: string): string {
  return value.toLowerCase().replace(/\s+/g, "-");
}

export function IncidentStatusBadge({
  status,
  className = "",
}: {
  status: IncidentStatus;
  className?: string;
}) {
  const { tStatus } = useI18n();
  return (
    <span
      className={`authority-v2-status authority-v2-incident-status authority-v2-incident-${slug(
        status,
      )} ${className}`.trim()}
    >
      {tStatus(status)}
    </span>
  );
}

export function NotificationStatusBadge({
  status,
  className = "",
}: {
  status: NotificationStatus;
  className?: string;
}) {
  const { t, tStatus } = useI18n();
  const Icon =
    status === "Acknowledged"
      ? CheckCircle2
      : status === "Sent"
        ? Send
        : status === "Failed"
          ? TriangleAlert
          : Clock3;
  const label =
    status === "Sent"
      ? t("authorityV2.sentSimulatedLabel")
      : status === "Failed"
        ? t("authorityV2.failedSimulatedLabel")
        : tStatus(status);
  return (
    <span
      className={`authority-v2-status authority-v2-notification-status authority-v2-notification-${slug(
        status,
      )} ${className}`.trim()}
    >
      <Icon size={12} />
      {label}
    </span>
  );
}

export function AuthorityIcon({
  definition,
  size = 18,
}: {
  definition: AuthorityDefinition;
  size?: number;
}) {
  const Icon =
    definition.icon === "trees"
      ? Trees
      : definition.icon === "building"
        ? Building2
        : ShieldAlert;
  return (
    <span
      className="authority-v2-authority-icon"
      style={{ ["--authority-accent" as string]: definition.accent }}
    >
      <Icon size={size} />
    </span>
  );
}
