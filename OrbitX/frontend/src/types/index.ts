export type Coordinate = [number, number];

export type Priority = "Critical" | "High" | "Medium" | "Low";

export type Detection = {
  id: string;
  region: string;
  coordinate: Coordinate;
  satellite: string;
  source?: string;
  sourceDataset?: string;
  sourceRowNumber?: string;
  frp: number;
  confidence: string;
  brightness: number;
  acquired: string;
  priority: Priority;
};

export type AlertItem = {
  id: string;
  region: string;
  municipality: string;
  coordinate: Coordinate;
  priority: Priority;
  count: number;
  latest: string;
  reason: string;
  cluster: string;
};

export type IncidentCluster = {
  id: string;
  region: string;
  coordinate: Coordinate;
  count: number;
  extent: string;
  period: string;
  priority: Priority;
  avgFrp: number;
  density: string;
};

export type IncidentBBox = {
  min_latitude: number;
  min_longitude: number;
  max_latitude: number;
  max_longitude: number;
};

export type IncidentZone = {
  id: string;
  priority: Priority;
  priorityCategory: string;
  coordinate: Coordinate;
  bbox: IncidentBBox | null;
  observationCount: number;
  clusterNodeCount: number;
  firstObservation: string;
  lastObservation: string;
  estimatedAreaKm2: number | null;
  status: string;
  frpMedianMw: number | null;
  source?: string;
  sourceDataset?: string;
  sourceObservationIds?: string[];
};

export type P1IncidentObservation = {
  detection_id: string;
  latitude: number | null;
  longitude: number | null;
  acq_datetime_utc: string;
  frp_mw: number | null;
  confidence_raw?: string;
  confidence_class?: string;
  satellite?: string;
  daynight?: string;
  source_file?: string;
  source_row_number?: string;
  cluster_id?: string;
  window_id?: string;
};

export type P2SpreadForecast = {
  incident_id: string;
  horizon_hours: number;
  geometry: unknown;
  scenario_area_km2?: number;
  status?: string;
  source?: string;
  generatedAt?: string;
  modelStatus?: string;
  sourceIncidentId?: string;
  observationCount?: number;
};

export type UavMissionEvidence = {
  missionId: string;
  incidentId: string;
  status: string;
  simulationStatus?: string;
  platform?: string;
  incident?: IncidentZone | null;
  satelliteEvidence?: {
    source?: string;
    sourceDataset?: string;
    sourceRowNumber?: string;
    satellite?: string;
    detectionId?: string;
    acquisitionUtc?: string;
    firstObservationUtc?: string;
    lastObservationUtc?: string;
    observationCount?: number;
    frpMedianMw?: number | null;
    confidenceClass?: string;
    sourceFile?: string;
  } | null;
  assessment?: any;
  sensorSwathM?: number | null;
};

export type MissionRouteWaypoint = {
  seq: number;
  latitude: number;
  longitude: number;
  kind: string;
};

export type MissionRoute = {
  missionId: string;
  incidentId: string;
  status: string;
  waypoints: MissionRouteWaypoint[];
  coveragePct?: number | null;
  coverageAreaKm2?: number | null;
  distanceKm?: number | null;
  durationMin?: number | null;
  windSpeedKmh?: number | null;
  batteryPct?: number | null;
  generatedAtUtc?: string;
  coveragePolygon?: Coordinate[];
  depotId?: string;
  depotName?: string;
  depotCoord?: Coordinate;
};

export type MapRoute = {
  from: { x: number; y: number };
  to: { x: number; y: number };
  progress: number;
  feasible: boolean;
  waypoints?: { x: number; y: number }[];
  phase?: "Preflight" | "Outbound" | "Inspection" | "Return" | "Complete";
};

export type AuthorityType = "Civil Protection" | "Forest Services" | "Local Authorities";
export type NotificationState = "Pending" | "Sent" | "Acknowledged" | "Failed";
export type PublicWarningState = "Not Issued" | "Pending Approval" | "Approved" | "Broadcast" | "Completed";

export type AppPage = "overview" | "map" | "detections" | "clusters" | "priorities" | "spread" | "missions" | "flight" | "authority";

export type Mission = {
  id: string;
  name: string;
  target: string;
  asset: string;
  planned: string;
  status: "Pending" | "Approved" | "In progress" | "Completed";
  objective: string;
};
