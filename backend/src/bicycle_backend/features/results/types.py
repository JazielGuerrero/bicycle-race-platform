from typing import Literal

from pydantic import BaseModel, ConfigDict, RootModel


class Finished(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    outcome: Literal["finished"]
    position: int
    duration_seconds: str


class DidNotFinish(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    outcome: Literal["did_not_finish"]


class Result(RootModel[Finished | DidNotFinish]):
    pass
