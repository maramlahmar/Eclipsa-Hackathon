# Member 2 quick start — P02 FireFuture + P03 Alert Brain

## 1. Git safety

Before applying this patch, confirm you are on your assigned personal branch (for example `member/hiba`) and that `git status` has no uncommitted work you need to preserve.

## 2. Apply

Extract this patch into the OrbitX repository root, preserving folder structure. It fills the existing P02/P03 placeholders and adds tests. It does not modify P01, frontend, shared schemas, API routes, or requirements.

## 3. Run tests (PowerShell, from OrbitX root)

```powershell
$env:PYTHONPATH = "$PWD\backend"
py -m pytest tests\earth_intelligence\test_weather.py tests\earth_intelligence\test_spread.py tests\earth_intelligence\test_geofencing.py tests\earth_intelligence\test_eti.py tests\adaptive_response -q
```

## 4. Try the real prepared weather data

```powershell
$env:PYTHONPATH = "$PWD\backend"
py -c "from earth_intelligence.prediction.weather import match_weather; p='data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv'; print(match_weather(p, 36.0, 3.0, '2026-11-27T10:00:00Z'))"
```

If the incident is outside the configured spatial/time tolerance, the function returns an explicit unavailable status. It does not invent weather.

## 5. Git commit

```powershell
git status
git add backend/earth_intelligence/prediction/weather.py backend/earth_intelligence/prediction/spread.py backend/earth_intelligence/risk/geofencing.py backend/earth_intelligence/risk/eti.py backend/adaptive_response/state_manager.py backend/adaptive_response/deduplication.py backend/adaptive_response/alert_engine.py backend/adaptive_response/event_processor.py backend/adaptive_response/orchestrator.py tests/earth_intelligence tests/adaptive_response docs/algorithms/member2_p02_p03_assumptions.md README_MEMBER2_P02_P03.md
git commit -m "Implement Member 2 P02 FireFuture and P03 Alert Brain baseline"
git push
```

## Important limitations

- Organizer wind/terrain values are simulation/demo data, not a real forecast.
- The 50-node grid is coarse; nearest-node matching is reported with distance and tolerance.
- Wind direction convention must be confirmed with the organizer.
- Spread coefficients are illustrative and uncalibrated.
- Four geofences are demonstration zones only.
- ETI is a forecast-horizon interval, not exact arrival time.
- P03 thresholds are configurable prototype values, not validated emergency thresholds.
- P01/P02/P03 shared schema integration still requires agreement with the other team members.


## 6. Run the end-to-end Member 2 demo

From OrbitX root:

```powershell
$env:PYTHONPATH = "$PWD\\backend"
py scripts\\run_member2_demo.py
```

The script uses an explicitly simulated incident and the actual normalized organizer wind/geofence files. It writes outputs under `data/03_OUTPUTS/member2_demo/`. It does not claim to use a real P01 incident.
