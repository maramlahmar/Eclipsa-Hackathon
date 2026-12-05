import type {
  Coordinate,
  IncidentBBox,
  P1IncidentObservation,
  Priority,
} from "../../types";

export type IncidentStatus =
  | "Detected"
  | "Under Verification"
  | "Confirmed"
  | "False Positive"
  | "Resolved";

export type NotificationStatus =
  | "Pending"
  | "Sent"
  | "Acknowledged"
  | "Failed";

export type AuthorityCategory =
  | "Civil Protection"
  | "Forest Services"
  | "Local Authorities";

export type AuthorityDefinition = {
  id: "CP" | "FS" | "LA";
  category: AuthorityCategory;
  nameKey: string;
  shortNameKey: string;
  responsibilityKey: string;
  buttonKey: string;
  accent: string;
  icon: "shield" | "trees" | "building";
};

export type IncidentFilters = {
  status: "all" | IncidentStatus;
  wilaya: "all" | string;
  severity: "all" | Priority;
  date: string;
};

export type JurisdictionResolution = {
  status: "resolved" | "partial" | "unavailable";
  wilaya: string | null;
  commune: string | null;
  source: "incident" | "boundary" | "none";
  boundaryName: string | null;
  noteKey: string;
};

export type AuthorityIncident = {
  id: string;
  name: string;
  status: IncidentStatus;
  detectedAt: string | null;
  lastObservationAt: string | null;
  latitude: number | null;
  longitude: number | null;
  coordinate: Coordinate | null;
  satellite: string | null;
  confidence: string | null;
  frpMw: number | null;
  estimatedAreaKm2: number | null;
  hotspotCount: number;
  clusterNodeCount: number;
  priority: Priority;
  priorityCategory: string;
  bbox: IncidentBBox | null;
  source: string;
  sourceDataset: string;
  wilaya: string | null;
  commune: string | null;
  jurisdiction: JurisdictionResolution | null;
  raw: any;
};

export type PropagationEstimate = {
  status: "available" | "insufficient" | "unavailable";
  speedKmh: number | null;
  bearingDeg: number | null;
  direction: string | null;
  sampleCount: number;
  windowHours: number | null;
  methodNoteKey: string;
};

export type ContextFeature = {
  id: string;
  name: string;
  category: string;
  distanceKm: number;
  source: string;
};

export type GeographicContext = {
  nearbyForests: ContextFeature[];
  nearbySettlements: ContextFeature[];
  nearbyRoads: ContextFeature[];
  criticalInfrastructure: ContextFeature[];
  threatenedAreas: ContextFeature[];
  populationAtRisk: number | null;
  affectedAreaHa: number | null;
  noteKeys: string[];
};

export type InterventionProgress = {
  treatedAreaHa: number | null;
  underInterventionAreaHa: number | null;
  awaitingInterventionAreaHa: number | null;
  status: string | null;
  lastUpdate: string | null;
  noteKey: string;
};

export type IncidentReport = {
  reportId: string;
  incidentId: string;
  generatedAt: string;
  lastDataUpdate: string | null;
  dataSources: string[];
  fire: {
    estimatedAreaHa: number | null;
    frpMw: number | null;
    confidence: string | null;
    hotspotCount: number;
    propagation: PropagationEstimate;
    lastObservationAt: string | null;
  };
  geographic: GeographicContext;
  intervention: InterventionProgress;
};

export type AuthorityAssignment = {
  definition: AuthorityDefinition;
  available: boolean;
  jurisdictionLabel: string | null;
  assignmentNoteKey: string;
};

export type NotificationRecord = {
  id: string;
  incidentId: string;
  authorityId: AuthorityDefinition["id"];
  authorityName: string;
  reportId: string;
  status: NotificationStatus;
  timestamp: string;
  channel: string;
  simulated: true;
  note?: string;
};

export type AuthorityNotificationState = {
  status: NotificationStatus;
  lastNotificationAt: string | null;
  records: NotificationRecord[];
  reportId: string | null;
};

export type NotificationPreviewField = {
  labelKey: string;
  value: string;
};

export type NotificationPreviewSection = {
  titleKey: string;
  fields: NotificationPreviewField[];
};

export type NotificationPreview = {
  authorityId: AuthorityDefinition["id"];
  authorityNameKey: string;
  introKey: string;
  sections: NotificationPreviewSection[];
  warningKeys: string[];
};

export type AuthorityWorkflowStore = {
  validations: Record<string, IncidentStatus>;
  notifications: NotificationRecord[];
};

export type ObservationBundle = {
  items: P1IncidentObservation[];
  loading: boolean;
  error: string | null;
};
