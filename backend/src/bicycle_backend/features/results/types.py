from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel


class Finished(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    outcome: Literal["finished"]
    position: Annotated[int, Field(gt=0)]
    duration_seconds: Annotated[str, Field(pattern=r"^[0-9]*[1-9][0-9]*$")]


class DidNotFinish(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    outcome: Literal["did_not_finish"]


class Result(RootModel[Finished | DidNotFinish]):
    pass
