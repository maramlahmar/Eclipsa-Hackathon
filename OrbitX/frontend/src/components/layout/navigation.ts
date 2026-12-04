import type { ComponentType } from "react";
import { Building2, LayoutDashboard, Layers2, Map, Navigation, Plane, Satellite, ShieldAlert } from "lucide-react";
import type { AppPage } from "../../types";

export const pageLabels: Record<AppPage, string> = {
  overview: "Overview",
  map: "National map",
  detections: "Observations",
  clusters: "Incident intelligence",
  priorities: "Alert center",
  spread: "Fire spread",
  missions: "UAV missions",
  flight: "Flight replay",
  authority: "Authority coordination",
};

export const navGroups: { title: string; items: { id: AppPage; label: string; icon: ComponentType<{ size?: number; strokeWidth?: number }> }[] }[] = [
  { title: "Command", items: [{ id: "overview", label: "Overview", icon: LayoutDashboard }, { id: "map", label: "National map", icon: Map }] },
  { title: "Intelligence", items: [{ id: "clusters", label: "Incidents", icon: Layers2 }, { id: "detections", label: "Fire intelligence", icon: Satellite }, { id: "spread", label: "Fire spread", icon: Navigation }, { id: "priorities", label: "Alert center", icon: ShieldAlert }] },
  { title: "Operations", items: [{ id: "missions", label: "UAV missions", icon: Plane }, { id: "flight", label: "Flight replay", icon: Navigation }, { id: "authority", label: "Authority coordination", icon: Building2 }] },
];
