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
