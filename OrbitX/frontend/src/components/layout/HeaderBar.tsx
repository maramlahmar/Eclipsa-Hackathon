import { ChevronRight, Menu, Plus } from "lucide-react";
import { pageLabels } from "./navigation";
import type { AppPage } from "../../types";

type BackendStatus = "checking" | "ok" | "down";

export function HeaderBar({ page, onMenu, onNewMission, backendStatus = "checking" }: { page: AppPage; onMenu: () => void; onNewMission: () => void; backendStatus?: BackendStatus }) {
  return (
    <header className="topbar">
      <div className="topbar-left"><button className="mobile-menu" onClick={onMenu} aria-label="Open navigation"><Menu size={19} /></button><div className="breadcrumb"><span>VIGIFEU DZ</span><ChevronRight size={13} /><b>{pageLabels[page]}</b></div></div>
      <div className="topbar-controls"><button className="top-new-mission" onClick={onNewMission}><Plus size={15} />Mission planner</button></div>
    </header>
  );
}
