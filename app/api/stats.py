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
