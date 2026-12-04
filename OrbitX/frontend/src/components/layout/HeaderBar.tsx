import { ChevronRight, Menu, Plus } from "lucide-react";
import { pageLabels } from "./navigation";
import type { AppPage } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

type BackendStatus = "checking" | "ok" | "down";

export function HeaderBar({ page, onMenu, onNewMission, backendStatus = "checking" }: { page: AppPage; onMenu: () => void; onNewMission: () => void; backendStatus?: BackendStatus }) {
  const { lang, setLang, t } = useI18n();
  const labels = pageLabels(t);
  return (
    <header className="topbar">
      <div className="topbar-left"><button className="mobile-menu" onClick={onMenu} aria-label="Open navigation"><Menu size={19} /></button><div className="breadcrumb"><span>{t("header.breadcrumb.root")}</span><ChevronRight size={13} /><b>{labels[page]}</b></div></div>
      <div className="topbar-controls">
        <label className="scope-select" style={{display:"inline-flex",gap:8,alignItems:"center"}}>
          <span>{t("header.language")}</span>
          <select value={lang} onChange={(e)=>setLang(e.target.value as any)} style={{background:"transparent",border:"none",color:"inherit",font:"inherit",cursor:"pointer"}}>
            <option value="fr">Français</option>
            <option value="ar">العربية</option>
          </select>
        </label>
        <button className="top-new-mission" onClick={onNewMission}><Plus size={15} />{t("header.missionPlanner")}</button>
      </div>
    </header>
  );
}
