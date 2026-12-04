import { useEffect, useState } from "react";
import { api } from "../services/api";
import { Check } from "lucide-react";
import { HeaderBar, type UserRole } from "../components/layout/HeaderBar";
import { Sidebar } from "../components/layout/Sidebar";
import { MissionModal } from "../components/uav/MissionModal";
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
import { fallbackDetections as detections } from "../services/data";
import type { AlertItem, AppPage, Coordinate, Detection, IncidentCluster, Mission } from "../types";
import "./app.css";

function nearestDetectionTo(coordinate: Coordinate) {
  return detections.reduce((best, item) => distanceKm(item.coordinate, coordinate) < distanceKm(best.coordinate, coordinate) ? item : best, detections[0]);
}

export default function App() {
  const [activePage, setActivePage] = useState<AppPage>("overview");
  const [selectedDetection, setSelectedDetection] = useState<string | null>(null);
  const [focus, setFocus] = useState<Coordinate | null>(null);
  const [selectedAlert, setSelectedAlert] = useState<string | null>(null);
  const [selectedCluster, setSelectedCluster] = useState("CL-024");
  const [flightTarget, setFlightTarget] = useState<Detection | null>(null);
  const [missions, setMissions] = useState(initialMissions);
  const [missionModal, setMissionModal] = useState(false);
  const [missionTarget, setMissionTarget] = useState<string | undefined>();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [toast, setToast] = useState("");
  const [backendStatus, setBackendStatus] = useState<"checking"|"ok"|"down">("checking");
  const [role, setRole] = useState<UserRole>(() => (localStorage.getItem('vigifeu_role') as UserRole) || 'operator');
  useEffect(() => { localStorage.setItem('vigifeu_role', role); }, [role]);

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

  function selectAlert(item: AlertItem) {
    setSelectedAlert(item.id);
    setFocus(item.coordinate);
    setSelectedDetection(null);
  }

  function openMission(target?: string) {
    setMissionTarget(target);
    setMissionModal(true);
  }

  function createMission(item: Mission) {
    setMissions((current) => [item, ...current]);
    setMissionModal(false);
    setActivePage("missions");
    setToast("Mission added to the local sample queue");
    window.setTimeout(() => setToast(""), 3600);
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
        <HeaderBar page={activePage} onMenu={() => setMobileOpen(true)} onNewMission={() => setActivePage("missions")} backendStatus={backendStatus} role={role} onRoleChange={setRole} />
        <main>
          {activePage === "overview" && <OverviewPage missions={missions} focus={focus} selectedDetection={selectedDetection} selectedAlert={selectedAlert} onDetectionSelect={selectDetection} onAlertSelect={selectAlert} onSendDrone={startMissionReplay} onPlanAlert={(item) => startMissionReplay(nearestDetectionTo(item.coordinate))} onContactAuthorities={(item) => { selectAlert(item); setActivePage("authority"); }} onClearSelection={() => setSelectedDetection(null)} onPageChange={setActivePage} />}
          {activePage === "map" && <LiveMapPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} onSendDrone={startMissionReplay} />}
          {activePage === "detections" && <DetectionsPage onSelect={(item) => { selectDetection(item); setActivePage("map"); }} />}
          {activePage === "clusters" && <ClustersPage focus={focus} onSelectCluster={selectCluster} selectedCluster={selectedCluster} />}
          {activePage === "spread" && <SpreadPage focus={focus} selectedDetection={selectedDetection} onDetectionSelect={selectDetection} />}
          {activePage === "priorities" && <PrioritiesPage onAlertSelect={selectAlert} />}
          {activePage === "missions" && <MissionsPage missions={missions} onPlan={() => openMission()} />}
          {activePage === "flight" && <FlightReplayPage target={flightTarget} onChooseTarget={() => setActivePage("map")} />}
          {activePage === "authority" && <AuthorityPage selectedAlertId={selectedAlert} onOpenAlertCenter={() => setActivePage("priorities")} role={role} />}
        </main>
      </div>
      {missionModal && <MissionModal onClose={() => setMissionModal(false)} onCreate={createMission} initialTarget={missionTarget} />}
      {toast && <div className="toast-message"><span><Check size={15} /></span>{toast}</div>}
    </div>
  );
}
