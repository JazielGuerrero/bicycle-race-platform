from pydantic import BaseModel, ConfigDict, field_validator


class Name(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str

    @field_validator("name")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Empty name")
        return value.strip()
