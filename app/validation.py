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
