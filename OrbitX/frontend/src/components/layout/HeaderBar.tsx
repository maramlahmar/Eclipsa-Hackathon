import { Bell, ChevronDown, ChevronRight, MapPin, Menu, Plus } from "lucide-react";
import { pageLabels } from "./navigation";
import type { AppPage } from "../../types";

type BackendStatus = "checking" | "ok" | "down";
export type UserRole = "operator" | "supervisor" | "admin";

export function HeaderBar({ page, onMenu, onNewMission, backendStatus = "checking", role = "operator", onRoleChange }: { page: AppPage; onMenu: () => void; onNewMission: () => void; backendStatus?: BackendStatus; role?: UserRole; onRoleChange?: (r: UserRole) => void }) {
  const statusLabel = backendStatus === "ok" ? "Backend connected" : backendStatus === "down" ? "Backend offline" : "Checking backend";
  const statusDetail = backendStatus === "ok" ? "Processed data available" : backendStatus === "down" ? "Demo fallback mode" : "Connecting...";

  return (
    <header className="topbar">
      <div className="topbar-left"><button className="mobile-menu" onClick={onMenu} aria-label="Open navigation"><Menu size={19} /></button><div className="breadcrumb"><span>VIGIFEU DZ</span><ChevronRight size={13} /><b>{pageLabels[page]}</b></div></div>
      <div className="topbar-controls"><div className="data-freshness" title={statusDetail}><span className={`freshness-dot ${backendStatus === "ok" ? "live" : backendStatus === "down" ? "offline" : ""}`} /><span><b>{statusLabel}</b><small>{statusDetail}</small></span></div><div className="topbar-divider" /><label className="scope-select" style={{display:"inline-flex",gap:6,alignItems:"center"}}><span>Role</span><select value={role} onChange={(e)=>onRoleChange?.(e.target.value as UserRole)} style={{background:"transparent",color:"inherit",border:"none"}}><option value="operator">Operator</option><option value="supervisor">Supervisor</option><option value="admin">Admin</option></select></label><button className="scope-select"><MapPin size={14} /><span>Algeria</span><ChevronDown size={14} /></button><button className="top-icon-button notification-button" aria-label="Notifications"><Bell size={17} /><i /></button><div className="user-chip"><span><b>Unified EOC</b><small>{role.charAt(0).toUpperCase()+role.slice(1)}</small></span><ChevronDown size={13} /></div><button className="top-new-mission" onClick={onNewMission}><Plus size={15} />Mission planner</button></div>
    </header>
  );
}
