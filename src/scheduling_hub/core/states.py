from typing import Literal


SyncAction = Literal["skip", "push", "pull", "diverged"]


def decide(ahead: int, behind: int) -> SyncAction:
    if ahead and behind:
        return "diverged"
    if ahead:
        return "push"
    if behind:
        return "pull"
    return "skip"
