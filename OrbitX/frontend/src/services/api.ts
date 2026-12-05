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
  p2GeofenceAssociation: (incidentId: string) => get<any>(`/api/p2/geofence-association?incident_id=${encodeURIComponent(incidentId)}`),
  p2ForecastFromP1: (limit = 10) => post<any>(`/api/p2/forecast-from-p1?limit=${limit}`, {}),
  p2LatestForecasts: () => get<any>('/api/p2/forecasts/latest'),
  p3Alerts: () => get<any>('/api/p3/alerts'),
  p3History: (incidentId?: string, limit = 200) => get<any>(`/api/p3/history?limit=${limit}${incidentId ? `&incident_id=${encodeURIComponent(incidentId)}` : ''}`),
  p3Evaluate: (limit = 20) => post<any>(`/api/p3/evaluate?limit=${limit}`, {}),
  p3EvaluateFromP1: (limit = 20) => post<any>(`/api/p3/evaluate-from-p1?limit=${limit}`, {}),
  p3EvaluateIncident: (incidentId: string) => post<any>(`/api/p3/evaluate-incident?incident_id=${encodeURIComponent(incidentId)}`, {}),
  p3AcknowledgeAlert: (alertId: string, actor = 'EOC_OPERATOR') => post<any>(`/api/p3/alerts/${encodeURIComponent(alertId)}/acknowledge?actor=${encodeURIComponent(actor)}`, {}),
  p3PublicWarnings: (params?: { incidentId?: string; alertId?: string; limit?: number }) => {
    const q = new URLSearchParams();
    if (params?.incidentId) q.set('incident_id', params.incidentId);
    if (params?.alertId) q.set('alert_id', params.alertId);
    if (params?.limit) q.set('limit', String(params.limit));
    const s = q.toString();
    return get<any>(`/api/p3/public-warnings${s ? `?${s}` : ''}`);
  },
  p3CreatePublicWarning: (body: any) => post<any>('/api/p3/public-warnings', body),
  p3ApprovePublicWarning: (warningId: string, body: any) => post<any>(`/api/p3/public-warnings/${encodeURIComponent(warningId)}/approve`, body),
  p3BroadcastPublicWarning: (warningId: string, body: any) => post<any>(`/api/p3/public-warnings/${encodeURIComponent(warningId)}/broadcast`, body),
  p4Evaluate: (body: any) => post<any>('/api/p4/evaluate', body),
  p5Plan: (body: any) => post<any>('/api/p5/plan', body),
  p5Simulate: (body: any) => post<any>('/api/p5/simulate', body),
  p5Mission: (missionId: string) => getByPath<any>(`/api/p5/missions/${encodeURIComponent(missionId)}`),
  p5Missions: () => get<any[]>('/api/p5/missions'),
  p6Assess: (body: any) => post<any>('/api/p6/assess', body),
  p6Latest: () => get<any>('/api/p6/latest'),
};
