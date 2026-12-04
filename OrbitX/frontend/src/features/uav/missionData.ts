import type { Mission } from "../../types";
import type { CandidateDepot } from "./types";

export const candidateDepots: CandidateDepot[] = [
  { id: "DEPOT-TIZI", name: "Tizi candidate", coord: [36.7118, 4.0459], mapPoint: { x: 62, y: 42 } },
  { id: "DEPOT-TARF", name: "El Tarf candidate", coord: [36.7672, 8.3138], mapPoint: { x: 94, y: 48 } },
];

export const initialMissions: Mission[] = [
  { id: "DEMO-MSN-014", name: "Eastern ridge reconnaissance", target: "Tizi Ouzou · CL-028", asset: "Atlas-Recon-X1", planned: "Scenario replay", status: "In progress", objective: "Visual perimeter check" },
  { id: "MSN-013", name: "Bouira perimeter check", target: "Bouira · CL-024", asset: "Atlas-Recon-X1", planned: "Scenario T+01:15", status: "Pending", objective: "Assess access and smoke direction" },
  { id: "MSN-012", name: "Akbou follow-up", target: "Bejaia · CL-019", asset: "Atlas-Recon-X1", planned: "Scenario T+02:00", status: "Pending", objective: "Confirm repeat observations" },
];
