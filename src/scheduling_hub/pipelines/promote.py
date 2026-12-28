import os
from pathlib import Path
from typing import Literal

from scheduling_hub.adapters import git
from scheduling_hub.core.branches import is_source
from scheduling_hub.models import Repo, StepResult
from scheduling_hub.steps import StepError, guarded


def _promote_test(path: Path) -> dict[str, object]:
    base = git.remote_head(path, "test")
    branches = [
        branch for branch in git.remote_branches(path, not_merged=base) if is_source(branch)
    ]
    merged: list[str] = []
    conflicts: list[str] = []
    data: dict[str, object] = {"to": "test", "merged": merged, "conflicts": conflicts}
    if not branches:
        return data

    tip = base
    with git.worktree(path, base) as checkout:
        for branch in branches:
            if not git.merge_source(checkout, branch):
                conflicts.append(branch)
                continue
            new_tip = git.head(checkout)
            if new_tip != tip:
                merged.append(branch)
                tip = new_tip

        if tip != base:
            git.push_promotion(checkout, tip, "test")
    if conflicts:
        raise StepError("Hay ramas fuente con conflictos.", data)
    return data


def _promote_prod(path: Path) -> dict[str, object]:
    test = git.remote_head(path, "test")
    prod = git.remote_head(path, "prod")
    if test == prod:
        return {"to": "prod", "action": "skip"}
    if not git.is_ancestor(path, prod, test):
        raise git.GitError("prod no puede avanzar por fast-forward desde test.")
    git.push_promotion(path, test, "prod")
    return {"to": "prod", "action": "push"}


def run(repo: Repo, to: Literal["test", "prod"]) -> StepResult:
    def promote(path: Path) -> dict[str, object]:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise git.GitError("La promoción se ejecuta en GitHub Actions.")
        if to not in ("test", "prod"):
            raise git.GitError(f"Destino de promoción inválido: {to!r}.")
        git.fetch(path, "origin", all_branches=True)
        return _promote_test(path) if to == "test" else _promote_prod(path)

    return guarded(repo, "promote", promote)
