from typing import Literal

from pydantic import BaseModel, ConfigDict


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str
    password: str


class Registration(Credentials):
    name: str
    role: Literal["organiser", "team_lead"]
