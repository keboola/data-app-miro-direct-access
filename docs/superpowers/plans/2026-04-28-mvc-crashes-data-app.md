# MVC Crashes Data App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Keboola Data App (FastAPI + small JS frontend) that visualizes and writes to the `out.c-data-app.mvc-crashes` table via the Keboola Query Service.

**Architecture:** Single-container app on `keboola/data-app-python-js`. Nginx (port 8888) reverse-proxies to FastAPI/uvicorn (port 8050). FastAPI exposes JSON endpoints backed by `keboola_query_service.Client`. Frontend is static HTML + ES modules (Chart.js, Leaflet) served from `app/static/`. No automated tests in v1 — verification is manual via local uvicorn + curl/browser.

**Tech Stack:** Python ≥ 3.11, FastAPI, uvicorn, Pydantic v2, `keboola-query-service` ≥ 0.2.0, vanilla JS ES modules, Chart.js (UMD), Leaflet. `uv` for Python deps.

**Reference:** Spec at `docs/superpowers/specs/2026-04-28-mvc-crashes-data-app-design.md`. All design decisions there are authoritative — re-read sections referenced from each task.

---

## Task 1: Initialize repository and project scaffolding

**Files:**
- Create: `.gitignore`
- Create: `pyproject.toml`
- Create: `README.md`

- [ ] **Step 1: Initialize git repo**

```bash
cd /Users/miroslavcillik/Projects/data-app-direct-access-skill
git init
git checkout -b main
```

- [ ] **Step 2: Write `.gitignore`**

```
.env
workspace.json
.venv/
__pycache__/
*.pyc
.DS_Store
.idea/
.vscode/
```

- [ ] **Step 3: Write `pyproject.toml`**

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
dev = [
    "python-dotenv>=1.0",
]

[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["."]
include = ["app*"]
```

- [ ] **Step 4: Write `README.md` (skeleton)**

```markdown
# MVC Crashes Data App

Keboola Data App that visualizes and writes to `out.c-data-app.mvc-crashes`.

## Local development

See `docs/superpowers/specs/2026-04-28-mvc-crashes-data-app-design.md` §7.

```

- [ ] **Step 5: Verify uv resolves dependencies**

```bash
uv sync
```

Expected: creates `.venv/`, installs FastAPI, uvicorn, keboola-query-service, pydantic. No errors.

- [ ] **Step 6: Commit**

```bash
git add .gitignore pyproject.toml README.md uv.lock docs/
git commit -m "chore: scaffold project with pyproject.toml, design spec, and plan"
```

---

## Task 2: keboola-config files

**Files:**
- Create: `keboola-config/nginx/sites/default.conf`
- Create: `keboola-config/supervisord/services/app.conf`
- Create: `keboola-config/setup.sh`

- [ ] **Step 1: Write `keboola-config/nginx/sites/default.conf`**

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

- [ ] **Step 2: Write `keboola-config/supervisord/services/app.conf`**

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

- [ ] **Step 3: Write `keboola-config/setup.sh`**

```bash
#!/bin/bash
set -Eeuo pipefail
cd /app && uv sync
```

- [ ] **Step 4: Make `setup.sh` executable**

```bash
chmod +x keboola-config/setup.sh
```

- [ ] **Step 5: Commit**

```bash
git add keboola-config/
git commit -m "chore: add keboola-config for nginx, supervisord, and setup.sh"
```

---

## Task 3: Validation module

**Files:**
- Create: `app/__init__.py`
- Create: `app/validation.py`

- [ ] **Step 1: Create `app/__init__.py` (empty file)**

```bash
mkdir -p app
touch app/__init__.py
```

- [ ] **Step 2: Write `app/validation.py`**

```python
"""Input validation and SQL-fragment builders.

The Keboola Query Service has no parameterized queries — every value
interpolated into SQL goes through this module.
"""
from datetime import date, time
from typing import Final

BOROUGHS: Final[frozenset[str]] = frozenset({
    "BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND",
})

MAX_TEXT_LEN: Final[int] = 200


class ValidationError(ValueError):
    """Raised when user input fails validation."""


def parse_int(value: object, field: str) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be an integer") from exc


def parse_float(value: object, field: str) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be a number") from exc


def parse_date(value: str, field: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be ISO date YYYY-MM-DD") from exc


def parse_time(value: str, field: str) -> time:
    try:
        return time.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be ISO time HH:MM") from exc


def parse_borough(value: str) -> str:
    upper = (value or "").strip().upper()
    if upper not in BOROUGHS:
        raise ValidationError(f"BOROUGH must be one of {sorted(BOROUGHS)}")
    return upper


def escape_sql_text(value: str, field: str) -> str:
    """Escape a free-text value for inclusion as a single-quoted SQL literal.

    Returns the inner content (no surrounding quotes). Caller wraps in `'...'`.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    if len(value) > MAX_TEXT_LEN:
        raise ValidationError(
            f"{field} exceeds max length {MAX_TEXT_LEN}"
        )
    return value.replace("'", "''")
```

- [ ] **Step 3: Verify module loads**

```bash
uv run python -c "from app.validation import BOROUGHS, parse_int, parse_borough; print(sorted(BOROUGHS)); print(parse_int('5', 'x'))"
```

Expected: `['BRONX', 'BROOKLYN', 'MANHATTAN', 'QUEENS', 'STATEN ISLAND']` then `5`.

- [ ] **Step 4: Commit**

```bash
git add app/__init__.py app/validation.py
git commit -m "feat(validation): add input validators and SQL escaper"
```

---

## Task 4: Storage wrapper

**Files:**
- Create: `app/storage.py`

- [ ] **Step 1: Write `app/storage.py`**

```python
"""Thin wrapper around keboola-query-service Client.

Reads the four platform-provided env vars at import time and exposes
`select` and `execute` helpers. Loads `.env` via python-dotenv when
available (dev only).
"""
import json
import os
from typing import Any

try:  # dev-only — silently ignored in container
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except ImportError:
    pass

from keboola_query_service import Client


class Storage:
    def __init__(self) -> None:
        self.branch_id = os.environ["BRANCH_ID"]
        manifest_path = os.environ["KBC_WORKSPACE_MANIFEST_PATH"]
        with open(manifest_path) as f:
            self.workspace_id = json.load(f)["workspaceId"]
        self.client = Client(
            base_url=os.environ["QUERY_SERVICE_URL"],
            token=os.environ["KBC_TOKEN"],
        )

    def select(self, sql: str) -> list[dict[str, Any]]:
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


storage = Storage()
```

- [ ] **Step 2: Verify import error path is sensible without env**

```bash
uv run python -c "import app.storage" 2>&1 | head -5
```

Expected: `KeyError: 'BRANCH_ID'` — confirms env vars are required as designed. (We'll set them up in Task 16 for local verification.)

- [ ] **Step 3: Commit**

```bash
git add app/storage.py
git commit -m "feat(storage): add query-service client wrapper"
```

---

## Task 5: Pydantic models

**Files:**
- Create: `app/models.py`

- [ ] **Step 1: Write `app/models.py`**

```python
"""Pydantic models for request/response payloads."""
from typing import Optional
from pydantic import BaseModel, Field


class CrashIn(BaseModel):
    """POST /api/crashes payload — the minimal-form scope from spec §4."""
    crash_date: str = Field(..., description="ISO date YYYY-MM-DD")
    crash_time: str = Field(..., description="ISO time HH:MM")
    borough: str
    latitude: float
    longitude: float
    zip_code: Optional[str] = None
    on_street_name: Optional[str] = None
    persons_injured: int = 0
    persons_killed: int = 0
    pedestrians_injured: int = 0
    pedestrians_killed: int = 0
    cyclist_injured: int = 0
    cyclist_killed: int = 0
    motorist_injured: int = 0
    motorist_killed: int = 0


class CrashOut(BaseModel):
    """GET /api/crashes row — typed projection of stored strings."""
    collision_id: Optional[str]
    crash_date: Optional[str]
    crash_time: Optional[str]
    borough: Optional[str]
    zip_code: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    on_street_name: Optional[str]
    cross_street_name: Optional[str]
    off_street_name: Optional[str]
    persons_injured: Optional[int]
    persons_killed: Optional[int]
    contributing_factor_vehicle_1: Optional[str]
    vehicle_type_code_1: Optional[str]


class StatsByDay(BaseModel):
    day: str
    crashes: int


class StatsByBorough(BaseModel):
    borough: str
    crashes: int


class StatsTopFactor(BaseModel):
    factor: str
    crashes: int


class StatsKpis(BaseModel):
    total_crashes: int
    persons_injured: int
    persons_killed: int


class CrashListResponse(BaseModel):
    rows: list[CrashOut]
    truncated: bool
    limit: int
```

- [ ] **Step 2: Verify**

```bash
uv run python -c "from app.models import CrashIn, CrashOut, CrashListResponse; print(CrashIn.model_fields.keys())"
```

Expected: list of all CrashIn field names.

- [ ] **Step 3: Commit**

```bash
git add app/models.py
git commit -m "feat(models): add pydantic request and response models"
```

---

## Task 6: FastAPI app skeleton

**Files:**
- Create: `app/main.py`

- [ ] **Step 1: Write `app/main.py`**

```python
"""FastAPI entrypoint.

POST / returns 200 to satisfy the Keboola startup probe.
GET / serves the SPA shell; static files mounted at /static/*.
"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="MVC Crashes Data App")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/", include_in_schema=False)
def startup_probe() -> PlainTextResponse:
    return PlainTextResponse("ok", status_code=200)


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict[str, str]:
    return {"status": "ok"}
```

- [ ] **Step 2: Create static dir placeholder**

```bash
mkdir -p app/static
echo "<!doctype html><title>placeholder</title>" > app/static/index.html
```

- [ ] **Step 3: Verify uvicorn starts and / responds**

```bash
# In one terminal:
uv run uvicorn app.main:app --port 8050 &
sleep 2
curl -s http://127.0.0.1:8050/healthz
curl -s -X POST http://127.0.0.1:8050/
curl -s http://127.0.0.1:8050/ | head -1
kill %1
```

Expected: `{"status":"ok"}`, `ok`, `<!doctype html><title>placeholder</title>`.

- [ ] **Step 4: Commit**

```bash
git add app/main.py app/static/index.html
git commit -m "feat(api): add fastapi skeleton with startup probe and static mount"
```

---

## Task 7: GET /api/crashes endpoint

**Files:**
- Create: `app/api/__init__.py`
- Create: `app/api/crashes.py`
- Modify: `app/main.py`

- [ ] **Step 1: Create `app/api/__init__.py` (empty)**

```bash
mkdir -p app/api
touch app/api/__init__.py
```

- [ ] **Step 2: Write `app/api/crashes.py` (read endpoint only — POST in Task 9)**

```python
"""/api/crashes — read and write endpoints."""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.models import CrashListResponse, CrashOut
from app.storage import storage
from app.validation import BOROUGHS, ValidationError, parse_borough, parse_date

router = APIRouter(prefix="/api/crashes", tags=["crashes"])

LIMIT = 5000

SELECT_SQL = """
SELECT
    "COLLISION_ID" AS "COLLISION_ID",
    "CRASH_DATE"   AS "CRASH_DATE",
    "CRASH_TIME"   AS "CRASH_TIME",
    "BOROUGH"      AS "BOROUGH",
    "ZIP_CODE"     AS "ZIP_CODE",
    TRY_CAST("LATITUDE"  AS FLOAT)   AS "LATITUDE",
    TRY_CAST("LONGITUDE" AS FLOAT)   AS "LONGITUDE",
    "ON_STREET_NAME"             AS "ON_STREET_NAME",
    "CROSS_STREET_NAME"          AS "CROSS_STREET_NAME",
    "OFF_STREET_NAME"            AS "OFF_STREET_NAME",
    TRY_CAST("NUMBER_OF_PERSONS_INJURED" AS INTEGER) AS "PERSONS_INJURED",
    TRY_CAST("NUMBER_OF_PERSONS_KILLED"  AS INTEGER) AS "PERSONS_KILLED",
    "CONTRIBUTING_FACTOR_VEHICLE_1" AS "CONTRIBUTING_FACTOR_VEHICLE_1",
    "VEHICLE_TYPE_CODE_1"           AS "VEHICLE_TYPE_CODE_1"
FROM "out.c-data-app"."mvc-crashes"
"""


def _build_where(borough: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> str:
    clauses: list[str] = []
    if borough:
        clauses.append(f"\"BOROUGH\" = '{parse_borough(borough)}'")
    if date_from:
        d = parse_date(date_from, "from")
        clauses.append(f"TRY_TO_DATE(\"CRASH_DATE\", 'MM/DD/YYYY') >= '{d.isoformat()}'")
    if date_to:
        d = parse_date(date_to, "to")
        clauses.append(f"TRY_TO_DATE(\"CRASH_DATE\", 'MM/DD/YYYY') <= '{d.isoformat()}'")
    return f"WHERE {' AND '.join(clauses)}" if clauses else ""


@router.get("", response_model=CrashListResponse)
def list_crashes(
    borough: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None, alias="from"),
    date_to: Optional[str] = Query(default=None, alias="to"),
) -> CrashListResponse:
    try:
        where = _build_where(borough, date_from, date_to)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sql = f"{SELECT_SQL} {where} LIMIT {LIMIT + 1}"
    rows = storage.select(sql)
    truncated = len(rows) > LIMIT
    rows = rows[:LIMIT]

    out: list[CrashOut] = []
    for r in rows:
        out.append(CrashOut(
            collision_id=r.get("COLLISION_ID"),
            crash_date=r.get("CRASH_DATE"),
            crash_time=r.get("CRASH_TIME"),
            borough=r.get("BOROUGH"),
            zip_code=r.get("ZIP_CODE"),
            latitude=r.get("LATITUDE"),
            longitude=r.get("LONGITUDE"),
            on_street_name=r.get("ON_STREET_NAME"),
            cross_street_name=r.get("CROSS_STREET_NAME"),
            off_street_name=r.get("OFF_STREET_NAME"),
            persons_injured=r.get("PERSONS_INJURED"),
            persons_killed=r.get("PERSONS_KILLED"),
            contributing_factor_vehicle_1=r.get("CONTRIBUTING_FACTOR_VEHICLE_1"),
            vehicle_type_code_1=r.get("VEHICLE_TYPE_CODE_1"),
        ))
    return CrashListResponse(rows=out, truncated=truncated, limit=LIMIT)
```

- [ ] **Step 3: Wire router into `app/main.py`**

Add at top of `app/main.py`:

```python
from app.api import crashes as crashes_api
```

Add after `app = FastAPI(...)`:

```python
app.include_router(crashes_api.router)
```

- [ ] **Step 4: Verify route registers (no live storage call yet)**

```bash
uv run python -c "from app.main import app; print([r.path for r in app.routes])"
```

Expected output includes `/api/crashes`.

(Live verification happens in Task 16 against a real workspace.)

- [ ] **Step 5: Commit**

```bash
git add app/api/__init__.py app/api/crashes.py app/main.py
git commit -m "feat(api): add GET /api/crashes with borough and date filters"
```

---

## Task 8: GET /api/stats/* endpoints

**Files:**
- Create: `app/api/stats.py`
- Modify: `app/main.py`

- [ ] **Step 1: Write `app/api/stats.py`**

```python
"""/api/stats — aggregations for charts."""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.models import StatsByBorough, StatsByDay, StatsKpis, StatsTopFactor
from app.storage import storage
from app.validation import ValidationError, parse_borough, parse_date

router = APIRouter(prefix="/api/stats", tags=["stats"])

TABLE = '"out.c-data-app"."mvc-crashes"'


def _build_where(borough: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> str:
    clauses: list[str] = []
    if borough:
        clauses.append(f"\"BOROUGH\" = '{parse_borough(borough)}'")
    if date_from:
        d = parse_date(date_from, "from")
        clauses.append(f"TRY_TO_DATE(\"CRASH_DATE\", 'MM/DD/YYYY') >= '{d.isoformat()}'")
    if date_to:
        d = parse_date(date_to, "to")
        clauses.append(f"TRY_TO_DATE(\"CRASH_DATE\", 'MM/DD/YYYY') <= '{d.isoformat()}'")
    return f"WHERE {' AND '.join(clauses)}" if clauses else ""


def _filters(borough: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> str:
    try:
        return _build_where(borough, date_from, date_to)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/by-day", response_model=list[StatsByDay])
def by_day(
    borough: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None, alias="from"),
    date_to: Optional[str] = Query(default=None, alias="to"),
) -> list[StatsByDay]:
    where = _filters(borough, date_from, date_to)
    sql = f"""
        SELECT
            TO_CHAR(TRY_TO_DATE("CRASH_DATE", 'MM/DD/YYYY'), 'YYYY-MM-DD') AS "DAY",
            COUNT(*) AS "CRASHES"
        FROM {TABLE} {where}
        GROUP BY 1
        HAVING "DAY" IS NOT NULL
        ORDER BY "DAY" ASC
    """
    rows = storage.select(sql)
    return [StatsByDay(day=r["DAY"], crashes=int(r["CRASHES"])) for r in rows]


@router.get("/by-borough", response_model=list[StatsByBorough])
def by_borough(
    date_from: Optional[str] = Query(default=None, alias="from"),
    date_to: Optional[str] = Query(default=None, alias="to"),
) -> list[StatsByBorough]:
    where = _filters(None, date_from, date_to)
    sql = f"""
        SELECT "BOROUGH", COUNT(*) AS "CRASHES"
        FROM {TABLE} {where}
        GROUP BY "BOROUGH"
        ORDER BY "CRASHES" DESC
    """
    rows = storage.select(sql)
    return [
        StatsByBorough(borough=r.get("BOROUGH") or "(unknown)", crashes=int(r["CRASHES"]))
        for r in rows
    ]


@router.get("/top-factors", response_model=list[StatsTopFactor])
def top_factors(
    borough: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None, alias="from"),
    date_to: Optional[str] = Query(default=None, alias="to"),
    limit: int = Query(default=10, ge=1, le=50),
) -> list[StatsTopFactor]:
    where = _filters(borough, date_from, date_to)
    sql = f"""
        SELECT "CONTRIBUTING_FACTOR_VEHICLE_1" AS "FACTOR", COUNT(*) AS "CRASHES"
        FROM {TABLE} {where}
        GROUP BY "FACTOR"
        HAVING "FACTOR" IS NOT NULL AND "FACTOR" <> ''
        ORDER BY "CRASHES" DESC
        LIMIT {int(limit)}
    """
    rows = storage.select(sql)
    return [StatsTopFactor(factor=r["FACTOR"], crashes=int(r["CRASHES"])) for r in rows]


@router.get("/kpis", response_model=StatsKpis)
def kpis(
    borough: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None, alias="from"),
    date_to: Optional[str] = Query(default=None, alias="to"),
) -> StatsKpis:
    where = _filters(borough, date_from, date_to)
    sql = f"""
        SELECT
            COUNT(*) AS "TOTAL",
            COALESCE(SUM(TRY_CAST("NUMBER_OF_PERSONS_INJURED" AS INTEGER)), 0) AS "INJ",
            COALESCE(SUM(TRY_CAST("NUMBER_OF_PERSONS_KILLED"  AS INTEGER)), 0) AS "KIL"
        FROM {TABLE} {where}
    """
    row = storage.select(sql)[0]
    return StatsKpis(
        total_crashes=int(row["TOTAL"]),
        persons_injured=int(row["INJ"]),
        persons_killed=int(row["KIL"]),
    )
```

- [ ] **Step 2: Wire into `app/main.py`**

Add to imports:

```python
from app.api import stats as stats_api
```

Add after the crashes router include:

```python
app.include_router(stats_api.router)
```

- [ ] **Step 3: Verify routes register**

```bash
uv run python -c "from app.main import app; [print(r.path) for r in app.routes if r.path.startswith('/api/stats')]"
```

Expected: `/api/stats/by-day`, `/api/stats/by-borough`, `/api/stats/top-factors`, `/api/stats/kpis`.

- [ ] **Step 4: Commit**

```bash
git add app/api/stats.py app/main.py
git commit -m "feat(api): add stats endpoints (by-day, by-borough, top-factors, kpis)"
```

---

## Task 9: POST /api/crashes endpoint

**Files:**
- Modify: `app/api/crashes.py`

- [ ] **Step 1: Add INSERT helpers + POST handler to `app/api/crashes.py`**

Append to the end of `app/api/crashes.py`:

```python
import uuid
from fastapi import status
from app.models import CrashIn
from app.validation import (
    escape_sql_text,
    parse_float,
    parse_int,
    parse_time,
)


def _us_date(iso: str) -> str:
    """Convert ISO YYYY-MM-DD → MM/DD/YYYY (the format already in the table)."""
    d = parse_date(iso, "crash_date")
    return d.strftime("%m/%d/%Y")


def _hhmm(iso: str) -> str:
    t = parse_time(iso, "crash_time")
    return t.strftime("%H:%M")


@router.post("", status_code=status.HTTP_201_CREATED)
def create_crash(payload: CrashIn) -> dict[str, str]:
    try:
        borough = parse_borough(payload.borough)
        crash_date = _us_date(payload.crash_date)
        crash_time = _hhmm(payload.crash_time)
        lat = parse_float(payload.latitude, "latitude")
        lng = parse_float(payload.longitude, "longitude")
        zip_code = escape_sql_text(payload.zip_code or "", "zip_code")
        on_street = escape_sql_text(payload.on_street_name or "", "on_street_name")
        counts = {
            "NUMBER_OF_PERSONS_INJURED":     parse_int(payload.persons_injured, "persons_injured"),
            "NUMBER_OF_PERSONS_KILLED":      parse_int(payload.persons_killed, "persons_killed"),
            "NUMBER_OF_PEDESTRIANS_INJURED": parse_int(payload.pedestrians_injured, "pedestrians_injured"),
            "NUMBER_OF_PEDESTRIANS_KILLED":  parse_int(payload.pedestrians_killed, "pedestrians_killed"),
            "NUMBER_OF_CYCLIST_INJURED":     parse_int(payload.cyclist_injured, "cyclist_injured"),
            "NUMBER_OF_CYCLIST_KILLED":      parse_int(payload.cyclist_killed, "cyclist_killed"),
            "NUMBER_OF_MOTORIST_INJURED":    parse_int(payload.motorist_injured, "motorist_injured"),
            "NUMBER_OF_MOTORIST_KILLED":     parse_int(payload.motorist_killed, "motorist_killed"),
        }
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    collision_id = uuid.uuid4().hex
    location = f"({lat}, {lng})"

    columns = [
        "COLLISION_ID", "CRASH_DATE", "CRASH_TIME", "BOROUGH",
        "ZIP_CODE", "LATITUDE", "LONGITUDE", "LOCATION",
        "ON_STREET_NAME",
        *counts.keys(),
    ]
    values = [
        f"'{collision_id}'",
        f"'{crash_date}'",
        f"'{crash_time}'",
        f"'{borough}'",
        f"'{zip_code}'" if zip_code else "''",
        f"'{lat}'",
        f"'{lng}'",
        f"'{location}'",
        f"'{on_street}'",
        *[f"'{v}'" for v in counts.values()],
    ]
    cols_sql = ", ".join(f'"{c}"' for c in columns)
    vals_sql = ", ".join(values)
    sql = f'INSERT INTO "out.c-data-app"."mvc-crashes" ({cols_sql}) VALUES ({vals_sql})'
    storage.execute(sql)

    return {"collision_id": collision_id}
```

- [ ] **Step 2: Verify route registers and Pydantic validates payload shape**

```bash
uv run python -c "from app.main import app; [print(r.path, r.methods) for r in app.routes if getattr(r, 'path', '') == '/api/crashes']"
```

Expected: two lines, one with `{'GET'}` and one with `{'POST'}`.

- [ ] **Step 3: Commit**

```bash
git add app/api/crashes.py
git commit -m "feat(api): add POST /api/crashes with validation and uuid id"
```

---

## Task 10: Frontend scaffolding (HTML, CSS, vendor libs)

**Files:**
- Create: `app/static/index.html`
- Create: `app/static/style.css`
- Create: `app/static/vendor/chart.umd.min.js`
- Create: `app/static/vendor/leaflet.js`
- Create: `app/static/vendor/leaflet.css`
- Create: `app/static/vendor/images/` (Leaflet marker images)

- [ ] **Step 1: Replace placeholder `app/static/index.html`**

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>MVC Crashes</title>
  <link rel="stylesheet" href="/static/style.css">
  <link rel="stylesheet" href="/static/vendor/leaflet.css">
</head>
<body>
  <header>
    <h1>MVC Crashes</h1>
    <nav>
      <button data-tab="explore" class="active">Explore</button>
      <button data-tab="add">Add crash</button>
    </nav>
  </header>

  <section id="tab-explore" class="tab active">
    <div class="filters">
      <label>Borough
        <select id="f-borough">
          <option value="">All</option>
          <option>BRONX</option>
          <option>BROOKLYN</option>
          <option>MANHATTAN</option>
          <option>QUEENS</option>
          <option>STATEN ISLAND</option>
        </select>
      </label>
      <label>From <input type="date" id="f-from"></label>
      <label>To   <input type="date" id="f-to"></label>
      <button id="f-reload">Reload</button>
    </div>

    <div id="banner" class="banner hidden"></div>

    <div class="kpis">
      <div class="kpi"><div class="kpi-label">Persons injured</div><div id="kpi-injured" class="kpi-value">—</div></div>
      <div class="kpi"><div class="kpi-label">Persons killed</div> <div id="kpi-killed"  class="kpi-value">—</div></div>
      <div class="kpi"><div class="kpi-label">Total crashes</div>  <div id="kpi-total"   class="kpi-value">—</div></div>
    </div>

    <div id="map"></div>

    <div class="charts">
      <div class="chart-card"><canvas id="c-by-day"></canvas></div>
      <div class="chart-card"><canvas id="c-by-borough"></canvas></div>
    </div>
    <div class="charts">
      <div class="chart-card wide"><canvas id="c-top-factors"></canvas></div>
    </div>
  </section>

  <section id="tab-add" class="tab">
    <form id="crash-form">
      <label>Crash date <input type="date" name="crash_date" required></label>
      <label>Crash time <input type="time" name="crash_time" required></label>
      <label>Borough
        <select name="borough" required>
          <option value="">—</option>
          <option>BRONX</option><option>BROOKLYN</option><option>MANHATTAN</option>
          <option>QUEENS</option><option>STATEN ISLAND</option>
        </select>
      </label>
      <label>Latitude  <input type="number" step="any" name="latitude" required></label>
      <label>Longitude <input type="number" step="any" name="longitude" required></label>
      <label>ZIP code <input type="text" name="zip_code" pattern="\d*"></label>
      <label>On street name <input type="text" name="on_street_name" maxlength="200"></label>

      <fieldset>
        <legend>Persons</legend>
        <label>Injured <input type="number" name="persons_injured" min="0" value="0"></label>
        <label>Killed  <input type="number" name="persons_killed"  min="0" value="0"></label>
      </fieldset>
      <fieldset>
        <legend>Pedestrians</legend>
        <label>Injured <input type="number" name="pedestrians_injured" min="0" value="0"></label>
        <label>Killed  <input type="number" name="pedestrians_killed"  min="0" value="0"></label>
      </fieldset>
      <fieldset>
        <legend>Cyclists</legend>
        <label>Injured <input type="number" name="cyclist_injured" min="0" value="0"></label>
        <label>Killed  <input type="number" name="cyclist_killed"  min="0" value="0"></label>
      </fieldset>
      <fieldset>
        <legend>Motorists</legend>
        <label>Injured <input type="number" name="motorist_injured" min="0" value="0"></label>
        <label>Killed  <input type="number" name="motorist_killed"  min="0" value="0"></label>
      </fieldset>

      <button type="submit">Add crash</button>
      <div id="form-status"></div>
    </form>
  </section>

  <script src="/static/vendor/chart.umd.min.js"></script>
  <script src="/static/vendor/leaflet.js"></script>
  <script type="module" src="/static/app.js"></script>
</body>
</html>
```

- [ ] **Step 2: Write `app/static/style.css`**

```css
* { box-sizing: border-box; }
body { font-family: system-ui, sans-serif; margin: 0; color: #222; }
header { padding: 12px 24px; border-bottom: 1px solid #ddd; display: flex; align-items: center; gap: 24px; }
header h1 { margin: 0; font-size: 18px; }
nav button { padding: 6px 12px; border: 1px solid #bbb; background: #f8f8f8; cursor: pointer; }
nav button.active { background: #222; color: white; border-color: #222; }

.tab { display: none; padding: 16px 24px; }
.tab.active { display: block; }

.filters { display: flex; gap: 12px; align-items: end; margin-bottom: 12px; }
.filters label { display: flex; flex-direction: column; font-size: 12px; gap: 2px; }

.banner { padding: 8px 12px; background: #fff7d6; border: 1px solid #e6c200; border-radius: 4px; margin-bottom: 12px; }
.banner.hidden { display: none; }

.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 12px; }
.kpi { padding: 12px; border: 1px solid #ddd; border-radius: 4px; }
.kpi-label { font-size: 12px; color: #666; }
.kpi-value { font-size: 28px; font-weight: 600; }

#map { height: 420px; border: 1px solid #ddd; border-radius: 4px; margin-bottom: 12px; }

.charts { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
.chart-card { padding: 12px; border: 1px solid #ddd; border-radius: 4px; height: 280px; }
.chart-card.wide { grid-column: 1 / -1; }

form { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; max-width: 720px; }
form fieldset { grid-column: 1 / -1; display: flex; gap: 12px; }
form button[type=submit] { grid-column: 1 / -1; padding: 10px 16px; cursor: pointer; }
#form-status { grid-column: 1 / -1; min-height: 20px; }
#form-status.ok    { color: green; }
#form-status.error { color: #b00; }
```

- [ ] **Step 3: Vendor third-party libs**

```bash
mkdir -p app/static/vendor/images
curl -L -o app/static/vendor/chart.umd.min.js https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.js
curl -L -o app/static/vendor/leaflet.js  https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js
curl -L -o app/static/vendor/leaflet.css https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css
curl -L -o app/static/vendor/images/marker-icon.png    https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/images/marker-icon.png
curl -L -o app/static/vendor/images/marker-icon-2x.png https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/images/marker-icon-2x.png
curl -L -o app/static/vendor/images/marker-shadow.png  https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/images/marker-shadow.png
```

- [ ] **Step 4: Verify static assets are served**

```bash
uv run uvicorn app.main:app --port 8050 &
sleep 2
curl -sI http://127.0.0.1:8050/static/style.css | head -1
curl -sI http://127.0.0.1:8050/static/vendor/chart.umd.min.js | head -1
curl -s   http://127.0.0.1:8050/ | grep -c "MVC Crashes"
kill %1
```

Expected: two `HTTP/1.1 200 OK` lines and a count `>=1`.

- [ ] **Step 5: Commit**

```bash
git add app/static/
git commit -m "feat(ui): add html shell, css, and vendored chart.js + leaflet"
```

---

## Task 11: Frontend `lib/api.js` and `lib/filters.js`

**Files:**
- Create: `app/static/lib/api.js`
- Create: `app/static/lib/filters.js`

- [ ] **Step 1: Write `app/static/lib/api.js`**

```javascript
const BASE = "/api";

async function getJSON(path, params) {
  const url = new URL(BASE + path, window.location.origin);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
    }
  }
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return r.json();
}

async function postJSON(path, body) {
  const r = await fetch(BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const detail = await r.text();
    throw new Error(detail || r.statusText);
  }
  return r.json();
}

export const api = {
  crashes:    (f) => getJSON("/crashes", f),
  byDay:      (f) => getJSON("/stats/by-day", f),
  byBorough:  (f) => getJSON("/stats/by-borough", f),
  topFactors: (f) => getJSON("/stats/top-factors", f),
  kpis:       (f) => getJSON("/stats/kpis", f),
  createCrash:(b) => postJSON("/crashes", b),
};
```

- [ ] **Step 2: Write `app/static/lib/filters.js`**

```javascript
export function readFilters() {
  return {
    borough: document.getElementById("f-borough").value || undefined,
    from:    document.getElementById("f-from").value    || undefined,
    to:      document.getElementById("f-to").value      || undefined,
  };
}

export function onFilterChange(handler) {
  document.getElementById("f-reload").addEventListener("click", handler);
  // Live updates on date change
  for (const id of ["f-borough", "f-from", "f-to"]) {
    document.getElementById(id).addEventListener("change", handler);
  }
}
```

- [ ] **Step 3: Verify files exist and are syntactically valid JS**

```bash
node --check app/static/lib/api.js && node --check app/static/lib/filters.js && echo OK
```

Expected: `OK`. (If `node` isn't installed locally, skip — the browser will catch syntax errors at load.)

- [ ] **Step 4: Commit**

```bash
git add app/static/lib/api.js app/static/lib/filters.js
git commit -m "feat(ui): add api wrapper and filter state helpers"
```

---

## Task 12: Frontend `lib/charts.js` and `lib/kpis.js`

**Files:**
- Create: `app/static/lib/charts.js`
- Create: `app/static/lib/kpis.js`

- [ ] **Step 1: Write `app/static/lib/charts.js`**

```javascript
const charts = {};

function makeOrUpdate(id, type, data, options) {
  const ctx = document.getElementById(id).getContext("2d");
  if (charts[id]) {
    charts[id].data = data;
    charts[id].options = options;
    charts[id].update();
    return;
  }
  charts[id] = new Chart(ctx, { type, data, options });
}

export function renderByDay(rows) {
  makeOrUpdate("c-by-day", "line", {
    labels: rows.map(r => r.day),
    datasets: [{ label: "Crashes per day", data: rows.map(r => r.crashes), tension: 0.2 }],
  }, { responsive: true, maintainAspectRatio: false });
}

export function renderByBorough(rows) {
  makeOrUpdate("c-by-borough", "bar", {
    labels: rows.map(r => r.borough),
    datasets: [{ label: "Crashes by borough", data: rows.map(r => r.crashes) }],
  }, { responsive: true, maintainAspectRatio: false });
}

export function renderTopFactors(rows) {
  makeOrUpdate("c-top-factors", "bar", {
    labels: rows.map(r => r.factor),
    datasets: [{ label: "Top contributing factors", data: rows.map(r => r.crashes) }],
  }, { indexAxis: "y", responsive: true, maintainAspectRatio: false });
}
```

- [ ] **Step 2: Write `app/static/lib/kpis.js`**

```javascript
export function renderKpis(k) {
  document.getElementById("kpi-injured").textContent = k.persons_injured.toLocaleString();
  document.getElementById("kpi-killed").textContent  = k.persons_killed.toLocaleString();
  document.getElementById("kpi-total").textContent   = k.total_crashes.toLocaleString();
}
```

- [ ] **Step 3: Verify**

```bash
node --check app/static/lib/charts.js && node --check app/static/lib/kpis.js && echo OK
```

Expected: `OK` (or skip if no node).

- [ ] **Step 4: Commit**

```bash
git add app/static/lib/charts.js app/static/lib/kpis.js
git commit -m "feat(ui): add charts and kpi renderers"
```

---

## Task 13: Frontend `lib/map.js`

**Files:**
- Create: `app/static/lib/map.js`

- [ ] **Step 1: Write `app/static/lib/map.js`**

```javascript
let map;
let layer;

function ensureMap() {
  if (map) return map;
  // Point Leaflet at our vendored marker images
  L.Icon.Default.imagePath = "/static/vendor/images/";
  map = L.map("map").setView([40.7128, -74.0060], 11);  // NYC
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "© OpenStreetMap",
    maxZoom: 19,
  }).addTo(map);
  layer = L.layerGroup().addTo(map);
  return map;
}

export function renderCrashes(rows) {
  ensureMap();
  layer.clearLayers();
  let plotted = 0;
  for (const r of rows) {
    if (r.latitude == null || r.longitude == null) continue;
    if (r.latitude === 0 && r.longitude === 0) continue;
    const killed = r.persons_killed || 0;
    const color = killed > 0 ? "#c0392b" : "#2980b9";
    L.circleMarker([r.latitude, r.longitude], {
      radius: 4, color, fillColor: color, fillOpacity: 0.7, weight: 1,
    }).bindPopup(popupHtml(r)).addTo(layer);
    plotted++;
  }
  return plotted;
}

function popupHtml(r) {
  const parts = [
    `<strong>${r.crash_date || ""} ${r.crash_time || ""}</strong>`,
    r.borough ? `<div>${r.borough}</div>` : "",
    r.on_street_name ? `<div>${r.on_street_name}</div>` : "",
    `<div>Injured: ${r.persons_injured ?? 0} · Killed: ${r.persons_killed ?? 0}</div>`,
  ];
  return parts.filter(Boolean).join("");
}
```

- [ ] **Step 2: Verify**

```bash
node --check app/static/lib/map.js && echo OK
```

Expected: `OK` (or skip if no node).

- [ ] **Step 3: Commit**

```bash
git add app/static/lib/map.js
git commit -m "feat(ui): add leaflet map renderer with severity-colored markers"
```

---

## Task 14: Frontend `lib/form.js`

**Files:**
- Create: `app/static/lib/form.js`

- [ ] **Step 1: Write `app/static/lib/form.js`**

```javascript
import { api } from "./api.js";

const NUMERIC = [
  "latitude", "longitude",
  "persons_injured", "persons_killed",
  "pedestrians_injured", "pedestrians_killed",
  "cyclist_injured", "cyclist_killed",
  "motorist_injured", "motorist_killed",
];

export function setupForm(onSuccess) {
  const form = document.getElementById("crash-form");
  const status = document.getElementById("form-status");

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    status.className = "";
    status.textContent = "Submitting...";

    const data = Object.fromEntries(new FormData(form).entries());
    for (const k of NUMERIC) {
      if (data[k] === "" || data[k] == null) {
        if (k === "latitude" || k === "longitude") continue; // required
        data[k] = 0;
      } else {
        data[k] = Number(data[k]);
      }
    }

    try {
      const out = await api.createCrash(data);
      status.className = "ok";
      status.textContent = `Saved. collision_id = ${out.collision_id}`;
      form.reset();
      onSuccess?.();
    } catch (err) {
      status.className = "error";
      status.textContent = `Error: ${err.message}`;
    }
  });
}
```

- [ ] **Step 2: Verify**

```bash
node --check app/static/lib/form.js && echo OK
```

Expected: `OK` (or skip if no node).

- [ ] **Step 3: Commit**

```bash
git add app/static/lib/form.js
git commit -m "feat(ui): add add-crash form handler"
```

---

## Task 15: Frontend `app.js` entrypoint

**Files:**
- Create: `app/static/app.js`

- [ ] **Step 1: Write `app/static/app.js`**

```javascript
import { api } from "/static/lib/api.js";
import { readFilters, onFilterChange } from "/static/lib/filters.js";
import { renderByDay, renderByBorough, renderTopFactors } from "/static/lib/charts.js";
import { renderKpis } from "/static/lib/kpis.js";
import { renderCrashes } from "/static/lib/map.js";
import { setupForm } from "/static/lib/form.js";

function setupTabs() {
  const buttons = document.querySelectorAll("nav button");
  const tabs = document.querySelectorAll(".tab");
  for (const b of buttons) {
    b.addEventListener("click", () => {
      buttons.forEach(x => x.classList.remove("active"));
      tabs.forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      document.getElementById(`tab-${b.dataset.tab}`).classList.add("active");
    });
  }
}

function showBanner(msg) {
  const b = document.getElementById("banner");
  if (msg) {
    b.textContent = msg;
    b.classList.remove("hidden");
  } else {
    b.classList.add("hidden");
  }
}

async function reload() {
  const f = readFilters();
  showBanner("");
  try {
    const [crashes, byDay, byBorough, topFactors, kpis] = await Promise.all([
      api.crashes(f),
      api.byDay(f),
      api.byBorough({ from: f.from, to: f.to }),
      api.topFactors(f),
      api.kpis(f),
    ]);
    renderKpis(kpis);
    renderByDay(byDay);
    renderByBorough(byBorough);
    renderTopFactors(topFactors);
    const plotted = renderCrashes(crashes.rows);
    if (crashes.truncated) {
      showBanner(`Showing first ${crashes.limit.toLocaleString()} crashes (results truncated). Plotted ${plotted} on the map.`);
    }
  } catch (err) {
    showBanner(`Error loading data: ${err.message}`);
  }
}

function init() {
  setupTabs();
  onFilterChange(reload);
  setupForm(() => {
    // Switch back to Explore and reload after a successful POST
    document.querySelector('nav button[data-tab="explore"]').click();
    reload();
  });
  reload();
}

document.addEventListener("DOMContentLoaded", init);
```

- [ ] **Step 2: Verify**

```bash
node --check app/static/app.js && echo OK
```

Expected: `OK` (or skip).

- [ ] **Step 3: Commit**

```bash
git add app/static/app.js
git commit -m "feat(ui): wire tabs, filters, charts, map, and form"
```

---

## Task 16: Local end-to-end smoke test

**Files:**
- Create: `.env` (gitignored — local only)
- Create: `workspace.json` (gitignored — local only)

Goal: prove the full stack works against a real Keboola workspace before declaring v1 done.

- [ ] **Step 1: Create a workspace in Keboola project 40 (manual, via UI)**

In Keboola UI for project 40 (`https://connection.eu-central-1.keboola.com/admin/projects/40`):
- Storage → Workspaces → New Workspace → SQL/Snowflake.
- After creation, copy its **workspace ID** (an integer or UUID, depending on project setup).

- [ ] **Step 2: Create a Storage API token (manual, via UI)**

- Settings → API Tokens → New token.
- Required scopes: read+write on bucket `out.c-data-app`, plus workspace access.
- Copy the token.

- [ ] **Step 3: Find the right `BRANCH_ID`**

- Branches → Default branch — copy its ID. (For most projects there's one default branch.)

- [ ] **Step 4: Write `.env` (gitignored)**

```
BRANCH_ID=<branch_id_from_step_3>
QUERY_SERVICE_URL=https://query-service.eu-central-1.keboola.com
KBC_TOKEN=<token_from_step_2>
KBC_WORKSPACE_MANIFEST_PATH=./workspace.json
```

- [ ] **Step 5: Write `workspace.json` (gitignored)**

```json
{ "workspaceId": "<workspace_id_from_step_1>" }
```

- [ ] **Step 6: Install dev deps**

```bash
uv sync --extra dev
```

- [ ] **Step 7: Start uvicorn**

```bash
uv run uvicorn app.main:app --reload --port 8050
```

- [ ] **Step 8: Smoke-test the read path**

In a second terminal:

```bash
curl -s "http://127.0.0.1:8050/api/stats/kpis" | head -c 300
curl -s "http://127.0.0.1:8050/api/stats/by-borough" | head -c 300
curl -s "http://127.0.0.1:8050/api/crashes?borough=BROOKLYN" | head -c 300
```

Expected: each returns valid JSON. The `kpis` endpoint should return non-zero counts.

- [ ] **Step 9: Smoke-test the write path**

```bash
curl -s -X POST http://127.0.0.1:8050/api/crashes \
  -H "Content-Type: application/json" \
  -d '{
    "crash_date": "2026-04-28",
    "crash_time": "10:30",
    "borough": "BROOKLYN",
    "latitude": 40.6782,
    "longitude": -73.9442,
    "zip_code": "11201",
    "on_street_name": "TEST STREET",
    "persons_injured": 1
  }'
```

Expected: `{"collision_id":"<32-char-hex>"}`.

Then verify the row appears in the table:

```bash
curl -s "http://127.0.0.1:8050/api/crashes?borough=BROOKLYN" | grep -c "TEST STREET"
```

Expected: `1` (or more if the test was run multiple times).

- [ ] **Step 10: Smoke-test the UI**

Open `http://127.0.0.1:8050/` in a browser. Verify:
- KPIs show numbers
- Map shows colored dots
- Three charts render
- Filters reload data
- Add-crash form submits and the new row appears after auto-reload

- [ ] **Step 11: Note any issues — no commit**

If anything fails, fix the relevant module and re-run the affected smoke test.

---

## Final commit + push (manual)

After Task 16 passes, push the branch:

```bash
git remote add origin <github-repo-url>   # if not already added
git push -u origin main
```

The user will then create the data app component config in Keboola pointing at this branch (per spec §5.1 / §6.2) and complete the production smoke test.
