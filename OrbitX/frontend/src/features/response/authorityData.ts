import type { AuthorityType, NotificationState } from "../../types";

export type AuthorityRecord = {
  id: string;
  type: AuthorityType;
  responsibility: string;
  channel: string;
  state: NotificationState;
  note: string;
  demo: true;
};

export const demonstrationAuthorities: AuthorityRecord[] = [
  { id: "AUTH-DEMO-CP", type: "Civil Protection", responsibility: "Emergency coordination and targeted SMS liaison", channel: "Institutional handoff", state: "Pending", note: "Demonstration record; no live authority account is connected.", demo: true },
  { id: "AUTH-DEMO-FS", type: "Forest Services", responsibility: "Forest context and field assessment", channel: "Institutional handoff", state: "Pending", note: "Demonstration record; no live authority account is connected.", demo: true },
  { id: "AUTH-DEMO-LA", type: "Local Authorities", responsibility: "Wilaya/APC measures and radio/TV coordination", channel: "Institutional handoff", state: "Pending", note: "Demonstration record; no live authority account is connected.", demo: true },
];
