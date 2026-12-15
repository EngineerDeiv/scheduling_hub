import os
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple, TypedDict

from scheduling_hub.core.branches import is_source


class GitError(RuntimeError):
    pass


class RebaseConflict(GitError):
    pass


class BranchStatus(TypedDict):
    branch: str
    upstream: str
    ahead: int
    behind: int
    dirty: bool


class _Tracking(NamedTuple):
    branch: str
    remote: str
    target: str
    upstream: str


def _text(output: bytes) -> str:
    return output.decode("utf-8", errors="replace").rstrip("\n")


def _error(command: str, result: subprocess.CompletedProcess[bytes]) -> GitError:
    detail = _text(result.stderr).strip()
    message = f"Falló git {command} (código {result.returncode})."
    return GitError(f"{message} {detail}" if detail else message)


def _run(
    path: Path,
    *args: str,
    check: bool = True,
    input_data: bytes | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        result = subprocess.run(
            ["git", *args],
            cwd=path,
            capture_output=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            stdin=subprocess.DEVNULL if input_data is None else None,
            input=input_data,
        )
        if check and result.returncode:
            command = args[1] if args[0] == "--literal-pathspecs" else args[0]
            raise _error(command, result)
        return result


def _git_path(path: Path, *args: str) -> Path:
    output = _run(path, "rev-parse", *args).stdout
    return Path(os.fsdecode(output.removesuffix(b"\n")))


def common_dir(path: Path) -> Path:
    root = _git_path(path, "--show-toplevel")
    if root.resolve() != path.resolve():
        raise GitError("La ruta registrada debe ser la raíz del repositorio.")
    return _git_path(path, "--path-format=absolute", "--git-common-dir")


def _branch(path: Path) -> str | None:
    result = _run(path, "symbolic-ref", "--quiet", "HEAD", check=False)
    if result.returncode == 1:
        return None
    if result.returncode:
        raise _error("symbolic-ref", result)
    return _text(result.stdout).removeprefix("refs/heads/")


def current_branch(path: Path) -> str:
    branch = _branch(path)
    if branch is None:
        raise GitError("HEAD está separado. Selecciona una rama local.")
    return branch


def _source_branch(path: Path) -> str:
    branch = current_branch(path)
    if not is_source(branch):
        raise GitError(f"La rama {branch!r} está reservada.")
    return branch


def _config(path: Path, key: str) -> str:
    result = _run(path, "config", "--get", key, check=False)
    if result.returncode not in (0, 1):
        raise _error("config", result)
    return _text(result.stdout)


def _remote(path: Path, branch: str | None) -> str:
    configured = _config(path, f"branch.{branch}.remote") if branch else ""
    return configured or "origin"


def _tracking(path: Path, branch: str) -> _Tracking:
    remote = _remote(path, branch)
    target = _config(path, f"branch.{branch}.merge") or f"refs/heads/{branch}"
    if remote == "." or not target.startswith("refs/heads/"):
        raise GitError(f"La rama {branch!r} debe seguir una rama remota.")
    result = _run(path, "rev-parse", "--symbolic-full-name", "@{upstream}", check=False)
    upstream = _text(result.stdout) if not result.returncode else ""
    if not upstream:
        upstream = f"refs/remotes/{remote}/{target.removeprefix('refs/heads/')}"
    return _Tracking(branch, remote, target, upstream)


def _revision(path: Path, ref: str) -> str | None:
    result = _run(path, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    if result.returncode == 1:
        return None
    if result.returncode:
        raise _error("rev-parse", result)
    return _text(result.stdout)


def _require_idle(path: Path) -> Path:
    git_dir = _git_path(path, "--absolute-git-dir")
    operations = (
        "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_START",
        "rebase-merge", "rebase-apply", "sequencer",
    )
    if any((git_dir / operation).exists() for operation in operations):
        raise GitError("Hay una operación de Git en curso.")
    return git_dir


def _staged_paths(path: Path, *options: str) -> set[bytes]:
    output = _run(
        path, "diff", "--cached", "--name-only", "--no-relative", "-z", *options, "--",
    ).stdout
    return set(output.split(b"\0")) - {b""}


def _commit(path: Path, message: str, selected: set[bytes] | None = None) -> str:
    if selected is None:
        _run(path, "commit", "-m", message)
    else:
        _run(
            path, "--literal-pathspecs", "commit", "--only", "-m", message,
            "--pathspec-from-file=-", "--pathspec-file-nul",
            input_data=b"\0".join(sorted(selected)) + b"\0",
        )
    return _text(_run(path, "rev-parse", "HEAD").stdout)


def commit(path: Path) -> dict[str, list[str]]:
    _source_branch(path)
    _require_idle(path)
    _run(path, "add", "--all")
    changes = _staged_paths(path, "--no-renames")
    if not changes:
        return {"commits": []}

    deleted = _staged_paths(path, "--find-renames", "--diff-filter=D")
    updated = changes - deleted
    today = date.today().isoformat()
    added_message = f"Adding notes {today}"
    deleted_message = f"deleted notes {today}"
    if not updated:
        return {"commits": [_commit(path, deleted_message)]}

    # Un archivo y el directorio que lo reemplaza pertenecen al mismo commit.
    separate = {
        name for name in deleted
        if not any(
            name.startswith(other + b"/") or other.startswith(name + b"/")
            for other in updated
        )
    }
    if separate:
        return {"commits": [
            _commit(path, added_message, changes - separate),
            _commit(path, deleted_message),
        ]}
    return {"commits": [_commit(path, added_message)]}


def fetch(path: Path, remote: str | None = None, *, all_branches: bool = False) -> dict[str, str]:
    name = remote or _remote(path, _branch(path))
    refspecs = [f"+refs/heads/*:refs/remotes/{name}/*"] if all_branches else []
    _run(path, "fetch", "--prune", "--no-tags", "--", name, *refspecs)
    return {"remote": name}


def status(path: Path) -> BranchStatus:
    tracking = _tracking(path, current_branch(path))
    local = _revision(path, "HEAD")
    remote = _revision(path, tracking.upstream)
    ahead = behind = 0
    if local and remote:
        counts = _run(path, "rev-list", "--left-right", "--count", f"{local}...{remote}").stdout
        ahead, behind = map(int, counts.split())
    elif local:
        ahead = int(_run(path, "rev-list", "--count", local).stdout)
    elif remote:
        behind = int(_run(path, "rev-list", "--count", remote).stdout)
    dirty = bool(_run(path, "status", "--porcelain", "-z").stdout)
    return {
        "branch": tracking.branch,
        "upstream": tracking.upstream,
        "ahead": ahead,
        "behind": behind,
        "dirty": dirty,
    }


def _push(path: Path, remote: str, source: str, target: str, *, track: bool = False) -> None:
    options = ["--set-upstream"] if track else []
    _run(path, "push", "--no-follow-tags", *options, "--", remote, f"{source}:{target}")


def push(path: Path) -> dict[str, str]:
    tracking = _tracking(path, _source_branch(path))
    branch = tracking.target.removeprefix("refs/heads/")
    if not is_source(branch):
        raise GitError(f"La rama remota {branch!r} está reservada.")
    _push(path, tracking.remote, "HEAD", tracking.target, track=True)
    return {"branch": branch}


def pull(path: Path, *, branch: str | None = None) -> dict[str, str]:
    _require_idle(path)
    if branch is None:
        upstream = _tracking(path, _source_branch(path)).upstream
        data = {"upstream": upstream}
    else:
        ref = f"refs/heads/{branch}"
        _run(path, "check-ref-format", ref)
        remote = _remote(path, branch)
        if remote == ".":
            raise GitError(f"La rama {branch!r} debe seguir una rama remota.")

        upstream = f"refs/remotes/{remote}/{branch}"
        data = {"branch": branch, "upstream": upstream}
        active = _branch(path) == branch
        refspecs = [f"{ref}:{upstream}"]
        if not active:
            # Git puede avanzar una rama inactiva sin cambiar de rama.
            refspecs.append(f"{ref}:{ref}")

        _run(path, "fetch", "--atomic", "--no-tags", "--refmap=", "--", remote, *refspecs)
        if not active:
            return data
        if _branch(path) != branch:
            raise GitError("La rama activa cambió durante la descarga.")

    _run(path, "merge", "--ff-only", "--no-autostash", "--", upstream)
    return data


def rebase(path: Path) -> dict[str, str]:
    tracking = _tracking(path, _source_branch(path))
    git_dir = _require_idle(path)
    result = _run(
        path, "rebase", "--no-autostash", "--no-update-refs", "--", tracking.upstream,
        check=False,
    )
    if not result.returncode:
        return {"upstream": tracking.upstream}

    if (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists():
        conflict = bool(_run(path, "ls-files", "--unmerged").stdout)
        _run(path, "rebase", "--abort")
        if conflict:
            raise RebaseConflict("El rebase se canceló por conflictos.")
    raise _error("rebase", result)


def rescue(path: Path) -> dict[str, str]:
    branch = _source_branch(path)
    name = f"rescue/{branch}-{date.today().isoformat()}"
    _push(path, _remote(path, branch), "HEAD", f"refs/heads/{name}")
    return {"branch": name}


def remote_head(path: Path, branch: str) -> str:
    commit_id = _revision(path, f"refs/remotes/origin/{branch}")
    if commit_id is None:
        raise GitError(f"No existe la rama remota origin/{branch}.")
    return commit_id


def remote_branches(path: Path) -> list[str]:
    prefix = "refs/remotes/origin/"
    refs = _text(_run(
        path, "for-each-ref", "--format=%(refname)%00%(symref)", prefix,
    ).stdout)
    branches = []
    for line in refs.splitlines():
        ref, symbolic = line.split("\0")
        if not symbolic:
            branches.append(ref.removeprefix(prefix))
    return branches


@contextmanager
def worktree(path: Path, commit_id: str) -> Iterator[Path]:
    with TemporaryDirectory(prefix="scheduling-hub-") as directory:
        checkout = Path(directory) / "checkout"
        _run(path, "worktree", "add", "--detach", str(checkout), commit_id)
        try:
            yield checkout
        finally:
            _run(path, "worktree", "remove", "--force", str(checkout))


def merge_source(path: Path, branch: str) -> bool:
    result = _run(
        path, "merge", "--no-ff", "--no-edit", "--", f"refs/remotes/origin/{branch}",
        check=False,
    )
    if not result.returncode:
        return True
    if not _run(path, "ls-files", "--unmerged").stdout:
        raise _error("merge", result)
    _run(path, "merge", "--abort")
    return False


def head(path: Path) -> str:
    return _text(_run(path, "rev-parse", "HEAD").stdout)


def is_ancestor(path: Path, ancestor: str, descendant: str) -> bool:
    result = _run(path, "merge-base", "--is-ancestor", ancestor, descendant, check=False)
    if result.returncode not in (0, 1):
        raise _error("merge-base", result)
    return result.returncode == 0


def push_promotion(path: Path, commit_id: str, branch: str) -> None:
    _push(path, "origin", commit_id, f"refs/heads/{branch}")
