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
