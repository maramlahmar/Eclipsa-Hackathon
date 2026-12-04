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

## 3) Quick smoke test
```powershell
cd C:\Users\ALEM\Eclipsa-Hackathon\OrbitX
python scripts/smoke_api.py
```

## Data rule
Use processed/cleaned data from `data/02_PROCESSED_DATA/` (see `data/04_DOCUMENTATION/DATA_READINESS_HANDOFF.md`). Do not use raw files as app input.
