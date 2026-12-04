from fastapi import APIRouter

router = APIRouter()

@router.get("/candidates")
def candidates():
    # Contract-shaped mock until P1 module is pushed. No fake confirmation.
    return {
        "status": "mock",
        "module": "P1 FireFingerprint",
        "items": [
            {
                "incident_id": "INC-DEMO-001",
                "latitude": 36.712,
                "longitude": 4.052,
                "footprint": None,
                "detection_count": 11,
                "mean_frp_mw": 16.8,
                "confidence_label": "High",
                "confidence_score": None,
                "explanation": "Repeated thermal observations in same area (demo).",
                "hypotheses": {
                    "wildfire_likelihood": 0.72,
                    "industrial_heat_likelihood": 0.19,
                    "agricultural_burn_likelihood": 0.38,
                    "false_positive_likelihood": 0.12,
                },
                "unknowns": ["land_cover_unavailable", "industrial_registry_unavailable"],
                "source": "mock_pending_p1",
            }
        ],
    }
