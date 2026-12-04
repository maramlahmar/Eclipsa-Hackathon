import type { AlertItem, Detection, IncidentCluster } from "../../types";

export const detections: Detection[] = [
  { id: "OBS-DEMO-01", region: "Tizi Ouzou", coordinate: [36.712, 4.052], satellite: "Scenario replay", frp: 18.4, confidence: "High", brightness: 336.8, acquired: "T+00:18", priority: "High" },
  { id: "OBS-DEMO-02", region: "Bejaia", coordinate: [36.748, 5.064], satellite: "Scenario replay", frp: 12.1, confidence: "Nominal", brightness: 329.1, acquired: "T+00:22", priority: "Medium" },
  { id: "OBS-DEMO-03", region: "Bouira", coordinate: [36.375, 3.902], satellite: "Scenario replay", frp: 27.6, confidence: "High", brightness: 342.7, acquired: "T+00:31", priority: "Critical" },
  { id: "OBS-DEMO-04", region: "Jijel", coordinate: [36.811, 5.768], satellite: "Scenario replay", frp: 8.6, confidence: "Nominal", brightness: 321.4, acquired: "T+00:39", priority: "Medium" },
  { id: "OBS-DEMO-05", region: "Batna", coordinate: [35.554, 6.168], satellite: "Scenario replay", frp: 31.8, confidence: "High", brightness: 348.2, acquired: "T+00:46", priority: "High" },
  { id: "OBS-DEMO-06", region: "Tizi Ouzou", coordinate: [36.684, 4.119], satellite: "Scenario replay", frp: 14.2, confidence: "Nominal", brightness: 331.6, acquired: "T+00:52", priority: "High" },
  { id: "OBS-DEMO-07", region: "Medea", coordinate: [36.268, 2.754], satellite: "Scenario replay", frp: 6.9, confidence: "Low", brightness: 316.3, acquired: "T+00:58", priority: "Low" },
  { id: "OBS-DEMO-08", region: "Skikda", coordinate: [36.872, 6.901], satellite: "Scenario replay", frp: 16.7, confidence: "High", brightness: 334.5, acquired: "T+01:04", priority: "Medium" },
];

export const alerts: AlertItem[] = [
  { id: "ALT-028", region: "Tizi Ouzou", municipality: "Ain El Hammam sector", coordinate: [36.712, 4.052], priority: "High", count: 11, latest: "T+00:18", reason: "Repeated detections across two overpasses", cluster: "CL-028" },
  { id: "ALT-024", region: "Bouira", municipality: "Tikjda forest edge", coordinate: [36.375, 3.902], priority: "Critical", count: 8, latest: "T+00:31", reason: "High sample FRP with dense nearby observations", cluster: "CL-024" },
  { id: "ALT-019", region: "Bejaia", municipality: "Akbou corridor", coordinate: [36.748, 5.064], priority: "Medium", count: 6, latest: "T+00:42", reason: "New group of scenario observations", cluster: "CL-019" },
  { id: "ALT-014", region: "Batna", municipality: "Aurès ridge", coordinate: [35.554, 6.168], priority: "High", count: 5, latest: "T+01:08", reason: "Illustrative perimeter expanded beyond its previous scenario area", cluster: "CL-014" },
];

export const clusterData: IncidentCluster[] = [
  { id: "CL-028", region: "Tizi Ouzou", coordinate: [36.712, 4.052], count: 11, extent: "4.8 km²", period: "08:12–09:42 UTC", priority: "High", avgFrp: 16.8, density: "Dense" },
  { id: "CL-024", region: "Bouira", coordinate: [36.375, 3.902], count: 8, extent: "3.1 km²", period: "07:48–09:31 UTC", priority: "Critical", avgFrp: 24.2, density: "Very dense" },
  { id: "CL-019", region: "Bejaia", coordinate: [36.748, 5.064], count: 6, extent: "2.6 km²", period: "08:54–09:38 UTC", priority: "Medium", avgFrp: 11.4, density: "Moderate" },
  { id: "CL-014", region: "Batna", coordinate: [35.554, 6.168], count: 5, extent: "2.1 km²", period: "06:50–09:08 UTC", priority: "High", avgFrp: 22.7, density: "Moderate" },
];
