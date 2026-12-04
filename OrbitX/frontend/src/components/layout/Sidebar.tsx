import { ChevronDown, MoreHorizontal, X } from "lucide-react";
import { navGroups } from "./navigation";
import type { AppPage } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

export function Sidebar({ active, onChange, mobileOpen, onClose }: { active: AppPage; onChange: (page: AppPage) => void; mobileOpen: boolean; onClose: () => void }) {
  const { t } = useI18n();
  const groups = navGroups(t);
  return (
    <>
      {mobileOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={onClose} />}
      <aside className={"sidebar " + (mobileOpen ? "sidebar-open" : "")}>
        <div className="brand-wrap"><img className="brand-logo" src="/assets/vigifeu-logo-lockup.png" alt="VIGIFEU DZ" /><button className="mobile-close" onClick={onClose} aria-label="Close menu"><X size={17} /></button></div>
        <div className="workspace-selector"><span className="workspace-mark">DZ</span><span><b>{t("app.eocName")}</b><small>{t("app.nationalCoordination")}</small></span><ChevronDown size={14} /></div>
        <nav className="main-nav" aria-label="Main navigation">
          {groups.map((group) => <div className="nav-group" key={group.title}><div className="nav-group-title">{group.title}</div>{group.items.map(({ id, label, icon: Icon }) => <button key={id} className={"nav-item " + (active === id ? "nav-item-active" : "")} onClick={() => { onChange(id); onClose(); }}><Icon size={17} strokeWidth={1.8} /><span>{label}</span></button>)}</div>)}
        </nav>
        <div className="sidebar-bottom"><div className="system-status"><span className="status-indicator" /><span><b>VIGIFEU DZ</b><small>{t("app.subtitle")}</small></span><MoreHorizontal size={17} /></div><div className="sidebar-footer"><span>VIGIFEU DZ</span><span>v0.1</span></div></div>
      </aside>
    </>
  );
}
