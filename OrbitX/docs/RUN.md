# Run VIGIFEU DZ (local)

## 1) Backend (FastAPI)
```powershell
cd C:\Users\ALEM\Eclipsa-Hackathon\OrbitX
python -m uvicorn backend.main:app --reload --port 8000
```
- Health: http://localhost:8000/health
- Docs: http://localhost:8000/docs

## 2) Frontend (Vite)
```powershell
cd C:\Users\ALEM\Eclipsa-Hackathon\OrbitX\frontend
npm install
npm run dev
```
Frontend defaults to API `http://localhost:8000`.

Optional `frontend/.env`:
```env
VITE_API_BASE_URL=http://localhost:8000
```

## 3) Quick smoke test (P1-P6 + data)
```powershell
cd C:\Users\ALEM\Eclipsa-Hackathon\OrbitX
python scripts/smoke_api.py
```

## 4) End-to-end P1->P2->P3 demo (API)
- `POST /api/p1/run?limit=1500&eps_km=5&min_samples=3&window_hours=24` (canonical P01 full pipeline)
- `POST /api/p2/forecast-from-p1?limit=10` (P2 forecasts for P1 incidents)
- `POST /api/p3/evaluate-from-p1?limit=20` (P3 alerts from P1 incidents)
- `POST /api/p3/simulate-progression?limit=3` (demo NEW/ESCALATION/EXPANSION/THREAT transitions)

UI also has one-click **Run P1->P2->P3** on Overview, plus P1/P2/P3 action buttons.

## 5) Role guard (demo)
Header role selector: `operator` (read-only authority actions), `supervisor/admin` (can record coordination/warning actions).

## Data rule
Use processed/cleaned data from `data/02_PROCESSED_DATA/` (see `data/04_DOCUMENTATION/DATA_READINESS_HANDOFF.md`). Do not use raw files as app input.
