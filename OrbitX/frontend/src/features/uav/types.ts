import type { Coordinate } from "../../types";

export type CandidateDepot = { id: string; name: string; coord: Coordinate; mapPoint: { x: number; y: number } };
export type MissionAssessmentRow = CandidateDepot & { distance: number; bearing: number; along: number; crosswind: number; outbound: number; returning: number; total: number; reserve: number; feasible: boolean };
export type FlightEvent = { time: string; title: string; detail: string; tone: "info" | "warning" | "success" | "critical" };
