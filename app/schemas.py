from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    TypeAdapter,
    field_validator,
    model_validator,
)

MAX_TESTS = 10000
MAX_BODY = 8 * 1024**2
MAX_XML = 5 * 1024**2
FAILURES = ("failed", "error")


def clean(value: str) -> str:
    if "\x00" in value:
        raise ValueError("NUL characters are not allowed")
    return value


def nonempty(value: str) -> str:
    if not value.strip():
        raise ValueError("Must not be blank")
    return clean(value)


Text = Annotated[str, AfterValidator(clean)]
Project = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")]
Branch = Annotated[str, StringConstraints(max_length=150), AfterValidator(nonempty)]
Environment = Annotated[str, StringConstraints(max_length=60), AfterValidator(nonempty)]
LabelKey = Annotated[str, StringConstraints(max_length=60), AfterValidator(nonempty)]
Label = Annotated[Text, StringConstraints(max_length=250)]


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    name: Annotated[str, AfterValidator(nonempty)] = Field(max_length=400)
    suite: Text = Field(default="", max_length=200)
    classname: Text = Field(default="", max_length=250)
    status: Literal["passed", "failed", "error", "skipped"]
    duration: float = Field(default=0, ge=0, le=604800)
    message: Text = Field(default="", max_length=8192)
    exception_type: Text = Field(default="", max_length=250)
    stack_trace: Text = Field(default="", max_length=65536)


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    project: Project
    build_id: Annotated[str, AfterValidator(nonempty)] = Field(max_length=128)
    branch: Branch
    commit_sha: str = Field(pattern=r"^[0-9a-fA-F]{7,64}$")
    environment: Environment
    build_url: str = Field(max_length=2048)
    started_at: AwareDatetime
    ended_at: AwareDatetime
    labels: dict[LabelKey, Label] = Field(default_factory=dict, max_length=32)
    tests: list[Case] = Field(max_length=MAX_TESTS)

    @field_validator("started_at", "ended_at", mode="before")
    @classmethod
    def timestamp(cls, value: object) -> datetime:
        if not isinstance(value, str) or len(value) > 40:
            raise ValueError("Expected an ISO 8601 timestamp with timezone")
        try:
            dt = datetime.fromisoformat(value)
            if dt.tzinfo is not None:
                return dt.astimezone(UTC)
        except (ValueError, OverflowError):
            pass
        raise ValueError("Expected an ISO 8601 timestamp with timezone")

    @field_validator("build_url")
    @classmethod
    def url(cls, value: str) -> str:
        parsed = TypeAdapter(HttpUrl).validate_python(clean(value))
        if parsed.username or parsed.password:
            raise ValueError("URL must not contain credentials")
        return str(parsed)

    @model_validator(mode="after")
    def valid_run(self) -> Self:
        if self.ended_at < self.started_at:
            raise ValueError("ended_at must be at or after started_at")
        if len({(t.suite, t.classname, t.name) for t in self.tests}) != len(self.tests):
            raise ValueError(
                "Test identities (suite, classname, name) must be unique within the run"
            )
        return self
