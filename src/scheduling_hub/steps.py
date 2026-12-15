import errno
import os
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from scheduling_hub.adapters import git
from scheduling_hub.models import Repo, StepResult

if os.name == "nt":
    import msvcrt
else:
    import fcntl


Operation = Callable[[Path], Mapping[str, object]]
STEPS: dict[str, Operation] = {
    "commit": git.commit,
    "fetch": git.fetch,
    "status": git.status,
    "push": git.push,
    "pull": git.pull,
    "rebase": git.rebase,
    "rescue": git.rescue,
}


class StepError(RuntimeError):
    def __init__(self, message: str, data: dict[str, object]) -> None:
        super().__init__(message)
        self.data = data


@contextmanager
def repo_lock(path: Path) -> Iterator[bool]:
    lock_path = git.common_dir(path) / "scheduling-hub.lock"
    with lock_path.open("a+b") as lock:
        try:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            yield False
            return

        yield True


def guarded(repo: Repo, step: str, operation: Operation | None = None) -> StepResult:
    try:
        with repo_lock(repo.path) as acquired:
            if not acquired:
                return StepResult(
                    repo.name, step, ok=False, busy=True, error="El repositorio está ocupado.",
                )
            action = STEPS[step] if operation is None else operation
            return StepResult(repo.name, step, ok=True, data=dict(action(repo.path)))
    except StepError as error:
        return StepResult(repo.name, step, ok=False, error=str(error), data=error.data)
    except Exception as error:
        return StepResult(repo.name, step, ok=False, error=str(error))


def pull_branch(repo: Repo, branch: str) -> StepResult:
    return guarded(repo, "pull", partial(git.pull, branch=branch))
