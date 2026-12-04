"""WebSocket endpoint for telemetry and event updates."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.uav_recon import CoverageRequest, SmartSweepService

router = APIRouter()
svc = SmartSweepService()


@router.websocket("/ws/p5/telemetry")
async def p5_telemetry(ws: WebSocket):
    await ws.accept()
    try:
        # Receive one config message; fallback to default demo target.
        try:
            msg = await asyncio.wait_for(ws.receive_text(), timeout=2.0)
            payload = json.loads(msg)
        except Exception:
            payload = {
                "incident_id": "INC-DEMO-001",
                "target_polygon": [[36.75, 3.05], [36.75, 3.06], [36.76, 3.06], [36.76, 3.05], [36.75, 3.05]],
                "sensor_swath_m": 450.0,
                "overlap": 0.2,
                "cruise_speed_kmh": 65.0,
            }

        req = CoverageRequest.model_validate(payload)
        plan = svc.plan(req)
        sim = svc.simulate(plan, cruise_speed_kmh=req.cruise_speed_kmh, tick_s=2.0)
        mission_id = plan.mission_id
        await ws.send_json({"type": "plan", "mission_id": mission_id, "plan": plan.model_dump()})
        for frame in sim.frames:
            await ws.send_json({"type": "telemetry", "mission_id": mission_id, "frame": frame.model_dump()})
            await asyncio.sleep(0.05)
        await ws.send_json({"type": "done", "mission_id": mission_id, "final": {"progress_pct": 100.0, "coverage_pct": sim.final_coverage_pct, "battery_pct": sim.final_battery_pct}})
    except WebSocketDisconnect:
        return
    except Exception as e:
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        try:
            await ws.close()
        except Exception:
            pass
