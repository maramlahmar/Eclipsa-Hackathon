# VIGIFEU DZ

### From space-based observations to actionable wildfire intelligence

**OrbitX · ECLIPSA Hackathon · AstroTech / Space Technology**

![Status](https://img.shields.io/badge/status-hackathon%20prototype-blue)
![Approach](https://img.shields.io/badge/approach-explainable%20intelligence-228B22)
![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-3178C6)
![Backend](https://img.shields.io/badge/backend-FastAPI-009688)

**Detect. Understand. Anticipate. Respond.**

VIGIFEU DZ is a wildfire monitoring and decision-support prototype for Algeria. It combines satellite incident detection, forecast/risk analysis, UAV mission feasibility/simulation, alerting, and authority-coordination workflows in one web platform.

> **Safety / honesty:** UAV movement and telemetry are **simulated** (no real drone control). Prediction/risk outputs are decision-support only and must be interpreted with stated assumptions/limitations. Public warning broadcast is blocked when no real provider is configured.

## The problem

A satellite thermal anomaly is a valuable observation, but it is not yet an operational decision. Wildfire response requires more than knowing where a potential fire is: authorities need to understand which incidents deserve attention, where the threat could evolve, what assets may be exposed, and whether aerial reconnaissance is feasible.

In Algeria, connecting these questions across large and diverse landscapes is particularly important. Satellite observations, environmental conditions, alerts and UAV mission constraints must be interpreted together rather than treated as isolated information streams.

The challenge is to close the gap between **detecting a potential wildfire and deciding what to do next**, while acknowledging uncertainty and maintaining human oversight.

## Our solution

VIGIFEU DZ transforms satellite-derived observations and environmental data into a connected wildfire decision-support workflow. It brings incident analysis, risk scenarios, alert prioritization, UAV feasibility, reconnaissance planning and mission adaptation into a single map-based web platform.

| Operational question | VIGIFEU response |
| --- | --- |
| Where are the candidate incidents? | P1 — FireFingerprint |
| Where could the threat evolve? | P2 — FireFuture |
| Which events require attention? | P3 — AlertBrain |
| Is aerial reconnaissance feasible? | P4 — DroneGuardian |
| How should reconnaissance be planned? | P5 — SmartSweep |
| Should the mission continue, adapt or abort? | P6 — MissionAutopilot |

The objective is not to replace emergency authorities, but to give them a clearer, more traceable basis for decisions.

## Modules (P1–P6)

- **P1 FireFingerprint (Earth Intelligence):** FIRMS-based candidate incident detection/clustering and prioritization.
- **P2 FireFuture:** spread/risk forecast and geofence exposure context (real data provenance).
- **P3 AlertBrain:** alert generation, deduplication, event history, and public-warning workflow (human approval required).
- **P4 DroneGuardian:** UAV feasibility (wind/endurance/range/reserve) using organizer data/specs.
- **P5 SmartSweep:** mission/coverage planning and simulation.
- **P6 MissionAutopilot:** mission adaptation decisions (CONTINUE / ADAPT / ABORT) based on real P4/P5 context.

## System architecture

The following diagram shows the conceptual decision workflow across the six modules. It represents their operational relationships, not a claim that every connection is a direct API dependency.

```mermaid
flowchart TD
    A[Satellite FIRMS observations] --> P1[P1 · FireFingerprint]
    B[Weather and wind data] --> P2[P2 · FireFuture]
    P1 --> P2
    P1 --> P3[P3 · AlertBrain]
    P2 --> P3
    P3 --> H[Human review and authority coordination]
    C[UAV and depot specifications] --> P4[P4 · DroneGuardian]
    B --> P4
    P4 --> P5[P5 · SmartSweep]
    P4 --> P6[P6 · MissionAutopilot]
    P5 --> P6
    P6 --> D[CONTINUE / ADAPT / ABORT]
```

The React interface provides the map-based interaction layer, while FastAPI serves the module APIs and processed datasets. SQLite supports alert and warning persistence in P3.

## Technical approach: explainable intelligence

Our engineering approach prioritizes interpretable, rule-based decision logic alongside spatial clustering and data-driven environmental inputs. This is a deliberate design choice for an emergency decision-support prototype, where users must understand the assumptions behind a recommendation.

- **Observation analysis:** FIRMS thermal observations are grouped into candidate incidents and prioritized. A thermal observation is evidence of a possible event, not proof of a confirmed wildfire.
- **Risk and spread scenarios:** environmental inputs support conditional assessments of potential evolution and exposure, rather than guaranteed predictions of a future fire perimeter.
- **Alert reasoning:** explicit rules support alert generation, deduplication and review.
- **Mission reasoning:** UAV constraints such as wind, range, endurance and reserve inform mission feasibility, planning and adaptation decisions.

### Why rule-based reasoning rather than supervised machine learning?

Supervised ML can provide valuable predictive capabilities when representative training data, reliable labels and suitable validation are available. For this prototype, explicit decision rules offer a practical way to express constraints, inspect the logic behind outputs and reproduce decisions under the same inputs.

This approach also has limitations: thresholds and assumptions need calibration, rules may not generalize to unfamiliar conditions, and predictive performance must be evaluated independently. We do not claim that rule-based models outperform ML without comparative evidence.

Future validated ML components could complement the existing architecture without removing its safety checks or human approval requirements.

## What makes VIGIFEU different?

- **Beyond detection:** the platform connects observation, interpretation, risk analysis and response planning.
- **Space-to-ground relevance:** satellite information is translated into operational questions relevant to wildfire response in Algeria.
- **Traceable decisions:** explicit reasoning and data provenance support review and debugging.
- **Mission-aware intelligence:** reconnaissance is evaluated against UAV constraints rather than assuming every mission is feasible.
- **Responsible autonomy:** simulated mission adaptation and human-approved public warning workflows maintain clear boundaries between recommendations and real-world actions.

## Tech stack

**Frontend**
- React + TypeScript + Vite
- Leaflet / React-Leaflet (map)
- Lucide React (icons)

**Backend**
- Python + FastAPI
- Uvicorn
- Pydantic
- SQLite (P3 alerts/warnings persistence)

**Data**
- Organizer/processed CSV/JSON/GeoJSON datasets under `data/`
- FIRMS detections, weather/wind datasets (including organizer wind grid), UAV/depot specs

## Repository structure

```text
OrbitX/
  backend/                 # FastAPI app, P1-P6 APIs/services
  frontend/                # React + Vite web app
  data/                    # Raw/processed/module data
  docs/                    # Screenshots and documentation
  tests/                   # Backend tests
```

## Run locally

Prerequisites: a Python environment with the backend dependencies installed, Node.js and npm, and the project datasets in their expected repository locations. Use the dependency versions specified by the repository. The commands below are retained from the original project README.

### 1) Backend (FastAPI)

From `OrbitX/`:

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

API base URL: `http://localhost:8000`

### 2) Frontend (Vite)

From `OrbitX/frontend/`:

```bash
npm install
npm run dev
```

Frontend dev URL (Vite default): `http://localhost:5173`

The frontend uses `VITE_API_BASE_URL` (defaults to `http://localhost:8000`).

## Build / checks

Frontend (`OrbitX/frontend/`):

```bash
npx tsc --noEmit
npm run build
```

Backend tests (`OrbitX/`):

```bash
python -m pytest tests/api tests/uav_recon -q
```

## Live demo — suggested jury walkthrough

Use an available scenario in the prototype to demonstrate the complete decision chain. The following is a suggested presentation sequence, not a record of completed tests.

| Step | Demonstration | What the jury should see |
| --- | --- | --- |
| 1 | Open FireFingerprint | Satellite observations, candidate incident grouping and priority |
| 2 | Inspect FireFuture | Conditional spread/risk and exposure context |
| 3 | Review AlertBrain | Alerts, event history and human approval workflow |
| 4 | Check DroneGuardian | Feasibility constraints and mission assessment |
| 5 | Open SmartSweep | Reconnaissance coverage and simulated mission plan |
| 6 | Inspect MissionAutopilot | A context-dependent CONTINUE, ADAPT or ABORT decision |

For the backup video, record the working interface and follow one scenario from observation to mission decision in 1–2 minutes. Clearly distinguish real input data from simulated UAV activity.

## Validation and limitations

The build and test commands above provide reproducible entry points for checking the implementation. No test pass rate, detection accuracy, forecast accuracy or operational response-time improvement is claimed here without measured results.

Key validation priorities include checking incident grouping against reference events, assessing forecast scenarios against observed fire evolution, testing alert deduplication and verifying UAV constraint handling across nominal and adverse scenarios.

Satellite coverage and observation quality, environmental data resolution, rule calibration and simplified spread assumptions can all affect the outputs. The prototype is not a certified emergency warning system or a deployed autonomous flight controller.

## Hosting note

- **Vercel** can host the frontend (`OrbitX/frontend`).
- The **backend must be hosted separately** (e.g. Render/Railway/Fly) because it serves APIs and reads/writes local project data/SQLite.
- Set frontend env var: `VITE_API_BASE_URL=https://<your-backend-url>`.

## Data & integration rules

- Use real processed/organizer data where available; label simulations clearly.
- Preserve provenance (source, timestamp, coordinates) in backend/audit records.
- Do not claim real SMS/public warning delivery without a configured provider.
- Do not claim real UAV telemetry/control.


## Expected impact

VIGIFEU DZ aims to support earlier situational awareness, clearer incident prioritization, more coordinated response planning and safer reconnaissance decisions. Potential users include civil protection teams, forest management services, emergency coordination centers and researchers.

These are intended benefits, not measured operational outcomes. Real-world impact would require field validation, stakeholder evaluation and integration with authorized emergency workflows.

## Future vision

Our vision is to evolve VIGIFEU DZ from a hackathon prototype into a validated, interoperable wildfire intelligence platform adapted to Algeria.

| Horizon | Planned development |
| --- | --- |
| Near term | Improve automated data ingestion, scenario coverage, reproducibility, and rule calibration using historical incidents. |
| Medium term | Validate detection and spread assessments; explore hybrid ML and rule-based methods where reliable training and evaluation data exist; integrate authorized alert providers. |
| Long term | Pilot the platform with relevant authorities, evaluate real-world UAV integrations subject to regulatory and safety approvals, and expand regional coverage. |

The long-term goal is a trustworthy decision-support ecosystem that connects Earth observation to emergency action while preserving data provenance, explainability and human oversight.

## Project team

Developed by **OrbitX** for the ECLIPSA Hackathon.

---

**VIGIFEU DZ — From satellite observations to informed decisions.**

*Because detecting a potential fire is only the beginning.*
