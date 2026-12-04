export type Coordinate = [number, number];

export type Priority = "Critical" | "High" | "Medium" | "Low";

export type Detection = {
  id: string;
  region: string;
  coordinate: Coordinate;
  satellite: string;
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
