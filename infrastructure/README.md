# Infrastructure

No infrastructure code is provisioned yet. Phase 1 is **local-first**: the app
runs on a workstation against the local filesystem. This document records how
the local abstractions are designed to map onto Azure when the deployment phase
begins, so that move requires no application rewrites.

## Storage → Azure Blob Storage

`backend/storage/` defines a `StorageBackend` ABC. Phase 1 uses
`LocalParquetStore` (files under `DATA_DIR`). The deployment phase implements
`AzureBlobStore` (currently a documented stub in `azure_blob.py`) and switches
to it via a single environment variable:

```
STORAGE_BACKEND=azure
```

The factory in `backend/storage/__init__.py` already branches on this value.
`AzureBlobStore` will use `azure-storage-blob`: one container per environment,
storage keys mapped directly to blob names.

## Scheduling → Azure Functions Timer triggers

`backend/jobs/scheduler.py` runs the refresh jobs locally via APScheduler. Each
job is a scheduler-agnostic `run()` function (`refresh_quotes`,
`refresh_indicators`), so an Azure Functions Timer trigger calls the *same*
function:

```python
# function_app.py (Azure Functions, future)
import azure.functions as func
from backend.jobs import refresh_quotes

app = func.FunctionApp()

@app.timer_trigger(schedule="0 */5 * * * *", arg_name="timer")
def quotes_timer(timer: func.TimerRequest) -> None:
    refresh_quotes.run()
```

Phase 1 job cadence (from the project spec): quotes every 5 min, indicators
every 15 min.

## Planned layout

```
infrastructure/
  azure/        # Azure Functions app (function_app.py, host.json) — later
  terraform/    # IaC for Functions, Storage, Static Web App — later
```

These directories are intentionally empty until the deployment phase.
