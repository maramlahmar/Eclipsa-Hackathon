# Regenerate DBSCAN experiment outputs

`dbscan_assignments.csv` is approximately 199 MB and is intentionally excluded
from the regular Git checkpoint because it exceeds GitHub's 100 MB file limit.
Keep the local copy unchanged. The runner and configuration metadata are
included so the full experiment can be reproduced when needed.

From the `OrbitX/` project directory, run the existing project environment:

```powershell
.venv-geospatial\Scripts\python.exe scripts\run_p01_dbscan_sensitivity.py `
  --output-dir data\03_MODULE_DATA\P01_FIREFINGERPRINT\experiments\DBSCAN_SENSITIVITY_REGENERATED
```

The separate output directory avoids overwriting the reviewed Phase 2 results.
The command writes the assignment CSV together with the experiment summary,
cluster summary, metadata, report, duplicate inspection, and canonical
traceability outputs. It reads the already tracked normalized, rejected,
metadata, and raw organizer inputs; it does not regenerate or change those
inputs. The default parameter grid and Earth radius are defined by the runner
and recorded in `dbscan_experiment_metadata.json`.

The assignment CSV is reproducible generated output; review its SHA-256 and the
other generated summaries before replacing or distributing any local copy.
