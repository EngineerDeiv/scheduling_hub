import os
from pathlib import Path
from typing import Literal

from scheduling_hub.adapters import git
from scheduling_hub.core.branches import is_source
from scheduling_hub.models import Repo, StepResult
from scheduling_hub.steps import StepError, guarded

def run(repo: Repo, to: Literal["test", "prod"]) -> StepResult:
    def promote(path: Path) -> dict[str, object]:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise git.GitError("La promoción se ejecuta en GitHub Actions.")
        if to not in ("test", "prod"):
            raise git.GitError(f"Destino de promoción inválido: {to!r}.")
        git.fetch(path, "origin", all_branches=True)
        return _promote_test(path) if to == "test" else _promote_prod(path)

    return guarded(repo, "promote", promote)
