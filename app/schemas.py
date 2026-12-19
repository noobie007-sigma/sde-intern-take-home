from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Call(Strict):
    caller_id: Text
    role: Literal["teen", "parent", "coach"]
    args: dict


class Students(Strict):
    name: Text | None = None


class Student(Strict):
    student_id: Text


class Sessions(Student):
    status: Literal["upcoming", "past"] | None = None


Day = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", json_schema_extra={"format": "date"})]


class Progress(Student):
    from_: Day | None = Field(None, alias="from")
    to: Day | None = None

    @model_validator(mode="after")
    def check_range(self):
        for value in (self.from_, self.to):
            if value:
                date.fromisoformat(value)
        if self.from_ and self.to and self.from_ > self.to:
            raise ValueError("Reversed bounds")
        return self


class Search(Strict):
    query: Text


class Move(Strict):
    session_id: Text
    new_datetime: str = Field(
        pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,6})?)?(Z|[+-]\d\d:\d\d)$",
        description="ISO 8601 timestamp with Z or an explicit UTC offset.",
    )

    @field_validator("new_datetime")
    @classmethod
    def aware(cls, value):
        if value[-1] != "Z" and int(value[-2:]) > 59:
            raise ValueError("Invalid offset")
        datetime.fromisoformat(value)
        return value


class Escalation(Student):
    reason: Text
    summary: Text


class Feedback(Student):
    text: Text


class ToolError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
