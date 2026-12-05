export const API_BASE = (import.meta as any).env?.VITE_API_BASE_URL || 'http://localhost:8000';

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

async function getByPath<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export const api = {
  health: () => get<any>('/health'),
  dataStatus: () => get<any>('/api/data/status'),
  depots: () => get<any>('/api/data/depots'),
  geofences: () => get<any>('/api/data/geofences'),
  firms: (limit=200) => get<any>(`/api/data/firms?limit=${limit}`),
  eonet: (limit=100) => get<any>(`/api/data/eonet?limit=${limit}`),
  p1Candidates: () => get<any>('/api/p1/candidates'),
  p1Priorities: (limit=50) => get<any>(`/api/p1/priorities?limit=${limit}`),
  p1Hypotheses: (limit=200) => get<any>(`/api/p1/hypotheses?limit=${limit}`),
  p1Run: (limit=1500) => post<any>(`/api/p1/run?limit=${limit}`, {}),
  p1Incidents: (limit=200) => get<any>(`/api/p1/incidents?limit=${limit}`),
  p1IncidentObservations: (incidentId: string) => get<any>(`/api/p1/incidents/${encodeURIComponent(incidentId)}/observations`),
  p2Forecast: (id: string) => get<any>(`/api/p2/forecast/${encodeURIComponent(id)}`),
  p2ForecastFromP1: (limit = 10) => post<any>(`/api/p2/forecast-from-p1?limit=${limit}`, {}),
  p2LatestForecasts: () => get<any>('/api/p2/forecasts/latest'),
  p3Alerts: () => get<any>('/api/p3/alerts'),
  p3Evaluate: (limit = 20) => post<any>(`/api/p3/evaluate?limit=${limit}`, {}),
  p3EvaluateFromP1: (limit = 20) => post<any>(`/api/p3/evaluate-from-p1?limit=${limit}`, {}),
  p4Evaluate: (body: any) => post<any>('/api/p4/evaluate', body),
  p5Plan: (body: any) => post<any>('/api/p5/plan', body),
  p5Simulate: (body: any) => post<any>('/api/p5/simulate', body),
  p5Mission: (missionId: string) => getByPath<any>(`/api/p5/missions/${encodeURIComponent(missionId)}`),
  p5Missions: () => get<any[]>('/api/p5/missions'),
  p6Assess: (body: any) => post<any>('/api/p6/assess', body),
  p6Latest: () => get<any>('/api/p6/latest'),
};
