from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Repo:
    name: str
    path: Path
    github: str | None = None


@dataclass(frozen=True, slots=True)
class Registry:
    repos: dict[str, Repo]


@dataclass(frozen=True, slots=True)
class StepResult:
    repo: str
    step: str
    ok: bool
    busy: bool = False
    error: str | None = None
    data: dict[str, object] = field(default_factory=dict)
