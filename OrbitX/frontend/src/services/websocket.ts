import { API_BASE } from "./api";

export function p5TelemetrySocket(onMessage: (msg: any) => void, onError?: (err: any) => void) {
  const wsBase = API_BASE.replace(/^http/, "ws");
  const ws = new WebSocket(`${wsBase}/api/ws/p5/telemetry`);
  ws.onmessage = (ev) => {
    try { onMessage(JSON.parse(ev.data)); } catch (e) { onError?.(e); }
  };
  ws.onerror = (e) => onError?.(e);
  return ws;
}
