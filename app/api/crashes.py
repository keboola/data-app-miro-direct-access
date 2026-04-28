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
