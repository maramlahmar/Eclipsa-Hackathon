import { useCallback, useEffect, useState } from "react";
import type {
  AuthorityDefinition,
  AuthorityNotificationState,
  AuthorityWorkflowStore,
  IncidentStatus,
  NotificationRecord,
} from "./authorityTypes";

const STORAGE_KEY = "vigifeu_authority_workflow_v1";

function emptyStore(): AuthorityWorkflowStore {
  return { validations: {}, notifications: [] };
}

function readStore(): AuthorityWorkflowStore {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return emptyStore();
    const parsed = JSON.parse(raw);
    return {
      validations:
        parsed && typeof parsed.validations === "object" && parsed.validations
          ? parsed.validations
          : {},
      notifications: Array.isArray(parsed?.notifications)
        ? parsed.notifications
        : [],
    };
  } catch {
    return emptyStore();
  }
}

function newRecordId(): string {
  const cryptoObject = globalThis.crypto;
  if (cryptoObject?.randomUUID) return cryptoObject.randomUUID();
  return `NTF-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function makeNotificationRecord(input: {
  incidentId: string;
  authority: AuthorityDefinition;
  authorityName: string;
  reportId: string;
  status: NotificationRecord["status"];
  channel: string;
  note?: string;
}): NotificationRecord {
  return {
    id: newRecordId(),
    incidentId: input.incidentId,
    authorityId: input.authority.id,
    authorityName: input.authorityName,
    reportId: input.reportId,
    status: input.status,
    timestamp: new Date().toISOString(),
    channel: input.channel,
    simulated: true,
    note: input.note,
  };
}

export function useAuthorityWorkflow() {
  const [store, setStore] = useState<AuthorityWorkflowStore>(readStore);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
    } catch {
      // Storage can be unavailable in private contexts; the workflow still
      // works for the current session.
    }
  }, [store]);

  const setValidation = useCallback(
    (incidentId: string, status: IncidentStatus) => {
      setStore((current) => ({
        ...current,
        validations: { ...current.validations, [incidentId]: status },
      }));
    },
    [],
  );

  const addNotification = useCallback((record: NotificationRecord) => {
    setStore((current) => ({
      ...current,
      notifications: [...current.notifications, record].slice(-600),
    }));
  }, []);

  const validationFor = useCallback(
    (incidentId: string): IncidentStatus | undefined =>
      store.validations[incidentId],
    [store.validations],
  );

  const notificationStateFor = useCallback(
    (
      incidentId: string,
      authorityId: AuthorityDefinition["id"],
    ): AuthorityNotificationState => {
      const records = store.notifications
        .filter(
          (record) =>
            record.incidentId === incidentId &&
            record.authorityId === authorityId,
        )
        .sort((left, right) => left.timestamp.localeCompare(right.timestamp));
      const latest = records.at(-1);
      return {
        status: latest?.status || "Pending",
        lastNotificationAt: latest?.timestamp || null,
        records,
        reportId: latest?.reportId || null,
      };
    },
    [store.notifications],
  );

  const recordsForIncident = useCallback(
    (incidentId: string): NotificationRecord[] =>
      store.notifications
        .filter((record) => record.incidentId === incidentId)
        .sort((left, right) => right.timestamp.localeCompare(left.timestamp)),
    [store.notifications],
  );

  return {
    store,
    setValidation,
    addNotification,
    validationFor,
    notificationStateFor,
    recordsForIncident,
  };
}
