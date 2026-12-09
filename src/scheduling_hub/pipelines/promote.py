import os
from pathlib import Path
from typing import Literal

from scheduling_hub.adapters import git
from scheduling_hub.core.branches import is_source
from scheduling_hub.models import Repo, StepResult
from scheduling_hub.steps import StepError, guarded


def _promote_tst(path: Path) -> dict[str, object]:
    base = git.remote_head(path, "tst")
    merged: list[str] = []
    conflicts: list[str] = []
    tip = base
    with git.worktree(path, base) as checkout:
        for branch in git.remote_branches(path):
            if not is_source(branch):
                continue
            if not git.merge_source(checkout, branch):
                conflicts.append(branch)
                continue
            new_tip = git.head(checkout)
            if new_tip != tip:
                merged.append(branch)
                tip = new_tip

        if tip != base:
            git.push_promotion(checkout, tip, "tst")
    data: dict[str, object] = {"to": "tst", "merged": merged, "conflicts": conflicts}
    if conflicts:
        raise StepError("Hay ramas fuente con conflictos.", data)
    return data


def _promote_prd(path: Path) -> dict[str, object]:
    tst = git.remote_head(path, "tst")
    prd = git.remote_head(path, "prd")
    if not git.is_ancestor(path, prd, tst):
        raise git.GitError("prd no puede avanzar por fast-forward desde tst.")
    if tst != prd:
        git.push_promotion(path, tst, "prd")
    return {"to": "prd", "action": "skip" if tst == prd else "push"}


def run(repo: Repo, to: Literal["tst", "prd"]) -> StepResult:
    def promote(path: Path) -> dict[str, object]:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise git.GitError("La promoción se ejecuta en GitHub Actions.")
        if to not in ("tst", "prd"):
            raise git.GitError(f"Destino de promoción inválido: {to!r}.")
        git.fetch(path, "origin", all_branches=True)
        return _promote_tst(path) if to == "tst" else _promote_prd(path)

    return guarded(repo, "promote", promote)
