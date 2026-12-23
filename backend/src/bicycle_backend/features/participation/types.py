from typing import Literal, Union

from pydantic import BaseModel, ConfigDict, field_validator, RootModel


class Name(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str

    @field_validator("name")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Empty name")
        return value.strip()


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_rider_identifiers: list[str]

    @field_validator("selected_rider_identifiers")
    @classmethod
    def canonical_riders(cls, values):
        return [canonical_uuid(value) for value in values]


class Registration(Selection):
    team_identifier: str

    @field_validator("team_identifier")
    @classmethod
    def canonical_team(cls, value):
        return canonical_uuid(value)


def canonical_uuid(value):
    from uuid import UUID

    if str(UUID(value)) != value:
        raise ValueError("Invalid identifier")
    return value


class Withdrawal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["withdraw"]


class Reentry(Selection):
    status: Literal["participating"]


class EntryPatch(RootModel[Union[Withdrawal, Reentry]]):
    pass
