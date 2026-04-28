# MVC Crashes Data App — Design

**Date:** 2026-04-28
**Author:** miro@keboola.com
**Status:** Approved (brainstorm)
**Target deploy:** Keboola project 40 on `connection.eu-central-1.keboola.com`
**Source table:** `out.c-data-app.mvc-crashes`

## 1. Overview

A Keboola Data App that reads from and writes to the `out.c-data-app.mvc-crashes` table using the **Keboola Query Service** (`keboola-query-service` Python client). It exposes:

- **Explore tab** — map of crashes, KPIs, and charts (per-day, per-borough, top contributing factors), filterable by borough and date range.
- **Add crash tab** — a small form that inserts a new crash row through the Query Service.

The app is deployed on the `keboola/data-app-python-js` base image and runs in a single container managed by Nginx + Supervisord (per the `keboola-data-app` skill).

## 2. Architecture

```
Browser
  │
  ▼
Nginx :8888           (base image, reverse-proxy)
  │
  ▼
FastAPI :8050         (uvicorn, managed by Supervisord)
  │
  ├─ GET  /                  → serve index.html
  ├─ POST /                  → 200 OK (Keboola startup probe)
  ├─ GET  /static/*          → JS, CSS, vendored Chart.js + Leaflet
  ├─ GET  /api/crashes       → SELECT (filters + LIMIT 5000) → JSON
  ├─ GET  /api/stats/by-day      → aggregated for line chart
  ├─ GET  /api/stats/by-borough  → aggregated for bar chart
  ├─ GET  /api/stats/top-factors → top contributing factors
  ├─ GET  /api/stats/kpis        → counts for KPI cards
  └─ POST /api/crashes       → INSERT new row (validated)
       │
       ▼
   keboola_query_service.Client
       │  uses BRANCH_ID, QUERY_SERVICE_URL, KBC_TOKEN, KBC_WORKSPACE_MANIFEST_PATH
       ▼
   Keboola Query Service → Snowflake table out.c-data-app.mvc-crashes
```

**Stack:**
- Backend: FastAPI + uvicorn, Python ≥ 3.11, managed by `uv`.
- Frontend: vanilla JS ES modules, Chart.js (charts), Leaflet (map), no build step.
- Storage access: `keboola-query-service` ≥ 0.2.0.

## 3. Backend layout

```
app/
├── main.py                  # FastAPI app, route mounting, root + POST /
├── api/
│   ├── crashes.py           # GET /api/crashes, POST /api/crashes
│   └── stats.py             # GET /api/stats/{by-borough,by-day,top-factors,kpis}
├── storage.py               # query-service-client wrapper (single Client instance)
├── models.py                # Pydantic models: CrashIn, CrashOut, StatsRow
├── validation.py            # Allow-lists, int/float/date coercers, SQL-string escaper
└── static/
    ├── index.html
    ├── app.js
    ├── style.css
    └── vendor/
        ├── chart.umd.min.js
        ├── leaflet.js
        └── leaflet.css
```

**Read query strategy.** All-STRING columns are cast on the way out so the frontend gets typed JSON:

- `TRY_CAST("LATITUDE" AS FLOAT)`, `TRY_CAST("LONGITUDE" AS FLOAT)`
- `TRY_CAST("NUMBER_OF_PERSONS_INJURED" AS INTEGER)` (and the other seven numeric columns)
- `TRY_TO_DATE("CRASH_DATE", 'MM/DD/YYYY')` for time-series aggregation; rows that don't parse drop out of the per-day chart but still appear on the map / borough chart.

**Write strategy.**
- New rows: `COLLISION_ID = UUID4 string`, `LOCATION = '(lat, lng)'` derived from form inputs.
- Numeric form fields default to `'0'` if omitted.
- The INSERT statement quotes column names and single-quotes string values; numeric values are coerced through `int()`/`float()` before being interpolated as bare numerics.

**Module rules.**
- `validation.py` is the **only** module that builds SQL fragments from user-controlled values.
- `storage.py` exposes `select(sql) -> list[dict]` and `execute(sql) -> None` — route handlers never touch the Client directly.
- `POST /` returns `200 OK` immediately to satisfy the Keboola startup probe.

## 4. Frontend layout

```
app/static/
├── index.html       # Tabs: "Explore" | "Add crash"
├── style.css
├── app.js           # ES module entry — wires tabs, fetches, renders
├── lib/
│   ├── api.js       # fetch() wrapper for /api/*
│   ├── filters.js   # Borough + date-range state, debounced reload
│   ├── map.js       # Leaflet init, marker layer
│   ├── charts.js    # Chart.js instances (borough bar, daily line, top factors)
│   ├── kpis.js      # "persons injured" / "persons killed" / total cards
│   └── form.js      # Add-crash form, client validation, POST /api/crashes
└── vendor/
    ├── chart.umd.min.js
    ├── leaflet.js
    └── leaflet.css
```

**Explore tab layout:**

```
┌──────────────────────────────────────────────────────────────┐
│ Borough [▾]   From [date]   To [date]              [Reload] │
├──────────────────────────────────────────────────────────────┤
│  KPI: Persons injured │ KPI: Persons killed │ Total crashes  │
├──────────────────────────────────────────────────────────────┤
│           Map (Leaflet, dots colored by severity)            │
├──────────────────────────────────────────────────────────────┤
│  Crashes per day (line)  │  By borough (bar)                 │
├──────────────────────────────────────────────────────────────┤
│  Top contributing factors (horizontal bar)                   │
└──────────────────────────────────────────────────────────────┘
```

**Add crash tab — fields (minimal scope):**

| Field | Type | Required | Notes |
|---|---|---|---|
| `CRASH_DATE` | date | yes | ISO; converted to `MM/DD/YYYY` for storage |
| `CRASH_TIME` | time | yes | ISO `HH:MM` |
| `BOROUGH` | dropdown | yes | One of the 5 NYC boroughs |
| `LATITUDE` | number | yes | Float |
| `LONGITUDE` | number | yes | Float |
| `ZIP_CODE` | text | no | digits only |
| `ON_STREET_NAME` | text | no | length-capped, single-quote-escaped |
| `NUMBER_OF_PERSONS_INJURED` | int | no | default 0 |
| `NUMBER_OF_PERSONS_KILLED` | int | no | default 0 |
| `NUMBER_OF_PEDESTRIANS_INJURED` | int | no | default 0 |
| `NUMBER_OF_PEDESTRIANS_KILLED` | int | no | default 0 |
| `NUMBER_OF_CYCLIST_INJURED` | int | no | default 0 |
| `NUMBER_OF_CYCLIST_KILLED` | int | no | default 0 |
| `NUMBER_OF_MOTORIST_INJURED` | int | no | default 0 |
| `NUMBER_OF_MOTORIST_KILLED` | int | no | default 0 |
| `COLLISION_ID` | (auto) | — | UUID4 |
| `LOCATION` | (auto) | — | `"(LAT, LNG)"` |

Contributing-factor and vehicle-type slots are **not** in v1's form (they remain queryable on read).

**Performance guard:** map render limited to a server-imposed `LIMIT 5000`; if the cap trips, a banner says results are truncated. Charts are aggregated server-side, so they're independent of row count.

On successful POST, the form shows a toast and switches to the Explore tab, which auto-reloads.

## 5. Storage access pattern

This is the canonical pattern that will be lifted into the `keboola-data-app` skill update.

### 5.1 Keboola-side configuration (operator)

The data app component config (created in the Keboola UI, **not** committed to the repo) must:

1. Point at this repo + the deploy branch.
2. Enable **Storage Access**.
3. Declare the output table mapping with `direct-grant`:

```json
{
  "storage": {
    "output": {
      "tables": [
        {
          "destination": "out.c-data-app.mvc-crashes",
          "unload_strategy": "direct-grant"
        }
      ]
    }
  }
}
```

`direct-grant` instructs the platform: don't unload the table into the container; instead, grant the data app's workspace direct write privileges on the destination. The platform then injects the four env vars in §5.2 at startup. No `dataApp.secrets` entries are required for this.

### 5.2 Env vars provided by the platform

| Variable | Purpose |
|---|---|
| `BRANCH_ID` | Storage branch the app is bound to |
| `QUERY_SERVICE_URL` | Stack-specific Query Service endpoint |
| `KBC_TOKEN` | Auth token for the Query Service |
| `KBC_WORKSPACE_MANIFEST_PATH` | Path to a JSON file containing `{"workspaceId": "..."}` |

### 5.3 `storage.py` wrapper

```python
import json, os
from keboola_query_service import Client

class Storage:
    def __init__(self) -> None:
        self.branch_id = os.environ["BRANCH_ID"]
        with open(os.environ["KBC_WORKSPACE_MANIFEST_PATH"]) as f:
            self.workspace_id = json.load(f)["workspaceId"]
        self.client = Client(
            base_url=os.environ["QUERY_SERVICE_URL"],
            token=os.environ["KBC_TOKEN"],
        )

    def select(self, sql: str) -> list[dict]:
        result = self.client.execute_query(
            branch_id=self.branch_id,
            workspace_id=self.workspace_id,
            statements=[sql],
        )[0]
        cols = [c.name for c in result.columns]
        return [dict(zip(cols, row)) for row in result.data]

    def execute(self, sql: str) -> None:
        self.client.execute_query(
            branch_id=self.branch_id,
            workspace_id=self.workspace_id,
            statements=[sql],
        )

storage = Storage()  # module-level singleton
```

### 5.4 Table identifier

Reads and writes use the fully-qualified, double-quoted form:
`"out.c-data-app"."mvc-crashes"` — bucket-stage.bucket-name in one quoted segment, table name in the next.

### 5.5 Input validation (mandatory)

The Query Service has **no parameterized queries**. Every value interpolated into SQL goes through `validation.py`:

- Numeric fields → `int()` / `float()` (raises on bad input)
- Date / time → `datetime.date.fromisoformat` / `datetime.time.fromisoformat`
- `BOROUGH` → membership check against `{"BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"}`
- Free-text fields → length cap (200 chars) + single-quote doubling (`'` → `''`)

Empty/unknown borough is rejected on write but tolerated on read.

## 6. Configuration

### 6.1 In the repo

`pyproject.toml`:

```toml
[project]
name = "mvc-crashes-data-app"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "keboola-query-service>=0.2.0",
    "pydantic>=2.7",
]

[project.optional-dependencies]
dev = ["python-dotenv>=1.0"]
```

`keboola-config/nginx/sites/default.conf`:

```nginx
server {
    listen 8888;
    server_name _;
    client_max_body_size 1m;

    location / {
        proxy_pass http://127.0.0.1:8050;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`keboola-config/supervisord/services/app.conf`:

```ini
[program:app]
command=uv run uvicorn app.main:app --host 127.0.0.1 --port 8050
directory=/app
autostart=true
autorestart=true
stdout_logfile=/dev/stdout
stdout_logfile_maxbytes=0
stderr_logfile=/dev/stderr
stderr_logfile_maxbytes=0
```

`keboola-config/setup.sh`:

```bash
#!/bin/bash
set -Eeuo pipefail
cd /app && uv sync
```

`.gitignore`:

```
.env
workspace.json
.venv/
__pycache__/
*.pyc
```

JS deps are vendored under `app/static/vendor/`; there is no `package.json`.

### 6.2 In Keboola

Per §5.1, the operator creates the data app component config in the project, points it at this repo + branch, enables Storage Access, and adds the `direct-grant` output mapping. No `dataApp.secrets` are required for storage access.

## 7. Local development

```bash
cd /path/to/repo
uv sync
uv run uvicorn app.main:app --reload --port 8050
# open http://127.0.0.1:8050
```

`storage.py` reads the same four env vars whether running in the container or locally. Locally we provide them via a gitignored `.env` (loaded with `python-dotenv` when present):

```
BRANCH_ID=<branch id from your project>
QUERY_SERVICE_URL=https://query-service.eu-central-1.keboola.com
KBC_TOKEN=<storage api token with workspace + table read/write scope>
KBC_WORKSPACE_MANIFEST_PATH=./workspace.json
```

`workspace.json` (also gitignored): `{"workspaceId": "<workspace_id>"}`.

The developer creates a workspace once in their dev project (UI → Workspaces → New) and reuses its ID. No code path changes between local and containerized — the only difference is where the env vars come from.

## 8. Open assumptions

These are baked into the design and worth re-confirming during implementation review:

1. `COLLISION_ID` for new rows is a UUID4 string (column is `STRING(16777216)` so no clash with existing integer-shaped IDs).
2. `LOCATION` is derived as `"(lat, lng)"` — matches the typical NYC OpenData format.
3. `CRASH_DATE` parsed with `TRY_TO_DATE(..., 'MM/DD/YYYY')`; rows that don't parse drop out of the time-series chart only.
4. Read endpoints cap at `LIMIT 5000` rows. The map shows a "results truncated" banner if the cap trips. Aggregations have no row cap.
5. No automated tests in v1 — manual smoke test against a dev workspace before release.
6. Borough allow-list is fixed to the five NYC boroughs.
7. Contributing-factor and vehicle-type-code slots 1–5 are read-only in v1 (form exposes none of them).

## 9. Skill update scope (follow-up after implementation)

The `keboola-data-app` skill should be extended with a "Storage access via Query Service" section covering:

1. **What `direct-grant` is** and how the `storage.output.tables` block makes the platform inject the four env vars.
2. **The four env vars** (`BRANCH_ID`, `QUERY_SERVICE_URL`, `KBC_TOKEN`, `KBC_WORKSPACE_MANIFEST_PATH`) — what each is for, where it comes from.
3. **Canonical `storage.py` wrapper** (the §5.3 sketch).
4. **Table identifier syntax** (`"bucket-stage.bucket-name"."table-name"`).
5. **Mandatory input validation** — Query Service has no parameterized queries; allow-lists, type coercion, and `'` doubling.
6. **Local development setup walkthrough** — creating a workspace, generating a Storage API token with the right scopes, writing `.env` and `workspace.json`, running uvicorn locally, and the `.gitignore` lines so secrets don't leak.
7. **Common errors** — missing manifest file, wrong workspace ID, token without `direct-grant` privileges, malformed table identifier.

The §5 of this design doc is the source for that skill section.
