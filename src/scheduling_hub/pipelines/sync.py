from pathlib import Path

from scheduling_hub.adapters import git
from scheduling_hub.core.branches import is_source
from scheduling_hub.core.states import decide
from scheduling_hub.models import Repo, StepResult
from scheduling_hub.steps import guarded


def _sync(path: Path) -> dict[str, object]:
    branch = git.current_branch(path)
    if not is_source(branch):
        return {"branch": branch, "action": "skip", "reason": "rama reservada"}

    commits = git.commit(path)["commits"]
    git.fetch(path)
    status = git.status(path)
    action = decide(status["ahead"], status["behind"])
    data: dict[str, object] = {**status, "commits": len(commits), "action": action}

    if action == "push":
        git.push(path)
    elif action == "pull":
        git.pull(path)
    elif action == "diverged":
        try:
            git.rebase(path)
        except git.RebaseConflict:
            rescue = git.rescue(path)
            data.update(action="rescue", rescue_branch=rescue["branch"])
        else:
            git.push(path)
            data["action"] = "rebase"

    return data


def run(repo: Repo) -> StepResult:
    return guarded(repo, "sync", _sync)
