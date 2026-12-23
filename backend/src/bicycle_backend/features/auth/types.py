from email_validator import validate_email
from typing import Literal
from pydantic import BaseModel, ConfigDict, field_validator


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        value = value.strip().lower()
        validate_email(value, check_deliverability=False, test_environment=True)
        return value

    @field_validator("password")
    @classmethod
    def nonempty(cls, value):
        if not value:
            raise ValueError("Empty password")
        return value


class Registration(Credentials):
    name: str
    role: Literal["organiser", "team_lead"]

    @field_validator("name")
    @classmethod
    def name_nonempty(cls, value):
        if not value.strip():
            raise ValueError("Empty name")
        return value.strip()
