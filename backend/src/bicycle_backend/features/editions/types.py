from datetime import datetime
import re
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, PositiveInt, field_validator


class Name(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str


class SetupPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str | None = None
    edition_year: PositiveInt | None = None
    responsible_organiser_identifier: str | None = None
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    time_zone: str | None = None
    route_text: str | None = None
    min_teams: PositiveInt | None = None
    max_teams: PositiveInt | None = None
    min_riders_per_team: PositiveInt | None = None
    max_riders_per_team: PositiveInt | None = None
    status: str | None = None

    @field_validator("name", "route_text")
    @classmethod
    def text(cls, value):
        if value is not None:
            if not value.strip():
                raise ValueError("Empty text")
            return value.strip()

    @field_validator("responsible_organiser_identifier")
    @classmethod
    def identifier(cls, value):
        if value is not None and str(UUID(value)) != value:
            raise ValueError("Invalid identifier")
        return value

    @field_validator("scheduled_start", "scheduled_end")
    @classmethod
    def timestamp(cls, value):
        if value is not None:
            if not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",
                value,
            ):
                raise ValueError("Expected timestamp with offset")
            datetime.fromisoformat(value)
        return value

    @field_validator("time_zone")
    @classmethod
    def zone(cls, value):
        if value is not None:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError):
                raise ValueError("Invalid time zone")
        return value
