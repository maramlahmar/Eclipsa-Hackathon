import { useEffect, useState } from "react";
import { api } from "../services/api";
import { HeaderBar } from "../components/layout/HeaderBar";
import { Sidebar } from "../components/layout/Sidebar";
import { OverviewPage } from "../features/overview/OverviewPage";
import { LiveMapPage } from "../features/map/LiveMapPage";
import { DetectionsPage } from "../features/satellite/DetectionsPage";
import { ClustersPage } from "../features/incidents/ClustersPage";
import { PrioritiesPage } from "../features/alerts/PrioritiesPage";
import { SpreadPage } from "../features/forecasts/SpreadPage";
import { MissionsPage } from "../features/uav/MissionsPage";
import { FlightReplayPage } from "../features/simulator/FlightReplayPage";
import { AuthorityPage } from "../features/response/AuthorityPage";
import { initialMissions } from "../features/uav/missionData";
import { distanceKm } from "../features/uav/missionAssessment";
import { loadDetections } from "../services/data";
import type { AlertItem, AppPage, Coordinate, Detection, IncidentCluster, Mission } from "../types";
import "./app.css";


export default function App() {
  const [activePage, setActivePage] = useState<AppPage>("overview");
  const [selectedDetection, setSelectedDetection] = useState<string | null>(null);
  const [focus, setFocus] = useState<Coordinate | null>(null);
  const [selectedAlert, setSelectedAlert] = useState<string | null>(null);
  const [selectedCluster, setSelectedCluster] = useState("CL-024");
  const [authorityIncidentId, setAuthorityIncidentId] = useState<string | null>(null);
  const [flightTarget, setFlightTarget] = useState<Detection | null>(null);
  const [missions, setMissions] = useState(initialMissions);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [backendStatus, setBackendStatus] = useState<"checking"|"ok"|"down">("checking");

  useEffect(() => {
    api.health().then(() => setBackendStatus("ok")).catch(() => setBackendStatus("down"));
  }, []);

  function selectDetection(item: Detection) {
    setSelectedDetection(item.id);
    setFocus(item.coordinate);
    setSelectedAlert(null);
  }

  function startMissionReplay(item: Detection) {
    selectDetection(item);
    setFlightTarget(item);
    setActivePage("flight");
  }

  function selectAlert(item: AlertItem & { incident_id?: string }) {
    setSelectedAlert(item.id);
    setFocus(item.coordinate);
    setSelectedDetection(null);
    setActivePage("map");
  }

  function openAuthorityFromAlert(item: AlertItem & { incident_id?: string }) {
    const incidentId = String((item as any).incident_id || "").trim() || null;
    setSelectedAlert(item.id);
    setFocus(item.coordinate);
    setSelectedDetection(null);
    if (incidentId) setAuthorityIncidentId(incidentId);
    setActivePage("authority");
  }

  function selectCluster(item: IncidentCluster) {
    setSelectedCluster(item.id);
    setFocus(item.coordinate);
    setSelectedDetection(null);
  }

  return (
    <div className="app-shell">
      <Sidebar active={activePage} onChange={setActivePage} mobileOpen={mobileOpen} onClose={() => setMobileOpen(false)} />
      <div className="main-column">
        <HeaderBar page={activePage} onMenu={() => setMobileOpen(true)} onNewMission={() => setActivePage("missions")} backendStatus={backendStatus} />
        <main>
          {activePage === "overview" && <OverviewPage missions={missions} focus={focus} selectedDetection={selectedDetection} selectedAlert={selectedAlert} onDetectionSelect={selectDetection} onAlertSelect={selectAlert} onSendDrone={startMissionReplay} onPlanAlert={(item) => { loadDetections().then((items)=>{ if(items.length){ const nearest = items.reduce((best:any,it:any)=> distanceKm(it.coordinate,item.coordinate)<distanceKm(best.coordinate,item.coordinate)?it:best, items[0]); startMissionReplay(nearest);} else { setActivePage("map"); setFocus(item.coordinate);} }).catch(()=>{ setActivePage("map"); setFocus(item.coordinate); }); }} onContactAuthorities={(item) => { selectAlert(item); setActivePage("authority"); }} onClearSelection={() => setSelectedDetection(null)} onPageChange={setActivePage} />}
          {activePage === "map" && <LiveMapPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} onSendDrone={startMissionReplay} />}
          {activePage === "detections" && <DetectionsPage onSelect={(item) => { selectDetection(item); setActivePage("map"); }} />}
          {activePage === "clusters" && <ClustersPage focus={focus} onSelectCluster={selectCluster} selectedCluster={selectedCluster} />}
          {activePage === "spread" && <SpreadPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} />}
          {activePage === "priorities" && <PrioritiesPage onAlertSelect={selectAlert} onOpenAuthority={openAuthorityFromAlert} />}
          {activePage === "missions" && <MissionsPage missions={missions} />}
          {activePage === "flight" && <FlightReplayPage target={flightTarget} onChooseTarget={() => setActivePage("map")} />}
          {activePage === "authority" && <AuthorityPage onOpenAlerts={() => setActivePage("priorities")} initialIncidentId={authorityIncidentId} />}
        </main>
      </div>


    </div>
  );
}
