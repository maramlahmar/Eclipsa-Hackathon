import type { ComponentType } from "react";
import { Building2, LayoutDashboard, Layers2, Map, Navigation, Plane, Satellite, ShieldAlert } from "lucide-react";
import type { AppPage } from "../../types";

export const pageLabels = (t: (k:string)=>string): Record<AppPage, string> => ({
  overview: t("nav.overview"),
  map: t("nav.map"),
  detections: t("nav.fireIntelligence"),
  clusters: t("nav.incidents"),
  priorities: t("nav.alerts"),
  spread: t("nav.spread"),
  missions: t("nav.missions"),
  flight: t("nav.flight"),
  authority: t("nav.authority"),
});

export const navGroups = (t: (k:string)=>string): { title: string; items: { id: AppPage; label: string; icon: ComponentType<{ size?: number; strokeWidth?: number }> }[] }[] => [
  { title: t("nav.command"), items: [{ id: "overview", label: t("nav.overview"), icon: LayoutDashboard }, { id: "map", label: t("nav.map"), icon: Map }] },
  { title: t("nav.intelligence"), items: [{ id: "clusters", label: t("nav.incidents"), icon: Layers2 }, { id: "detections", label: t("nav.fireIntelligence"), icon: Satellite }, { id: "spread", label: t("nav.spread"), icon: Navigation }, { id: "priorities", label: t("nav.alerts"), icon: ShieldAlert }] },
  { title: t("nav.operations"), items: [{ id: "missions", label: t("nav.missions"), icon: Plane }, { id: "flight", label: t("nav.flight"), icon: Navigation }, { id: "authority", label: t("nav.authority"), icon: Building2 }] },
];
