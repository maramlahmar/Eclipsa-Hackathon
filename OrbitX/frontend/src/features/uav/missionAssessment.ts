import type { Coordinate, Detection } from "../../types";
import type { MissionAssessmentRow } from "./types";
import { candidateDepots } from "./missionData";

// Organizer-provided Atlas-Recon-X1 simulation values from the project PRD.
// Keep these in one contract so UI telemetry and P04 assessment stay aligned.
export const UAV_SIMULATION_CONFIG = {
  maxEnduranceMinutes: 55,
  cruiseAirspeedKmh: 65,
  maxSafeWindKmh: 42,
  mandatoryReturnReservePct: 20,
  crosswindLimitKmh: 30,
  inspectionMinutes: 12,
  windKmh: 24,
  windBearing: 135,
} as const;

export function distanceKm(from: Coordinate, to: Coordinate) {
  const radians = (value: number) => value * Math.PI / 180;
  const dLat = radians(to[0] - from[0]);
  const dLon = radians(to[1] - from[1]);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(radians(from[0])) * Math.cos(radians(to[0])) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

export function routeBearing(from: Coordinate, to: Coordinate) {
  const radians = (value: number) => value * Math.PI / 180;
  const y = Math.sin(radians(to[1] - from[1])) * Math.cos(radians(to[0]));
  const x = Math.cos(radians(from[0])) * Math.sin(radians(to[0])) - Math.sin(radians(from[0])) * Math.cos(radians(to[0])) * Math.cos(radians(to[1] - from[1]));
  return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
}

export function assessCandidateDepots(target: Detection): MissionAssessmentRow[] {
  return candidateDepots.map((depot) => {
    const distance = distanceKm(depot.coord, target.coordinate);
    const bearing = routeBearing(depot.coord, target.coordinate);
    const along = UAV_SIMULATION_CONFIG.windKmh * Math.cos((UAV_SIMULATION_CONFIG.windBearing - bearing) * Math.PI / 180);
    const crosswind = Math.abs(UAV_SIMULATION_CONFIG.windKmh * Math.sin((UAV_SIMULATION_CONFIG.windBearing - bearing) * Math.PI / 180));
    const outbound = distance / Math.max(18, UAV_SIMULATION_CONFIG.cruiseAirspeedKmh + along) * 60;
    const returning = distance / Math.max(18, UAV_SIMULATION_CONFIG.cruiseAirspeedKmh - along) * 60;
    const total = outbound + UAV_SIMULATION_CONFIG.inspectionMinutes + returning;
    const reserve = Math.max(0, 100 - total / UAV_SIMULATION_CONFIG.maxEnduranceMinutes * 100);
    return { ...depot, distance, bearing, along, crosswind, outbound, returning, total, reserve, feasible: UAV_SIMULATION_CONFIG.windKmh <= UAV_SIMULATION_CONFIG.maxSafeWindKmh && crosswind <= UAV_SIMULATION_CONFIG.crosswindLimitKmh && reserve >= UAV_SIMULATION_CONFIG.mandatoryReturnReservePct };
  });
}
