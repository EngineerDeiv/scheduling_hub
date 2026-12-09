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



