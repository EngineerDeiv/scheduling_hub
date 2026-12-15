import json
import os
import subprocess
from pathlib import Path
from typing import NamedTuple

import pytest

from scheduling_hub.cli import main
from scheduling_hub.config import load_registry, promotion_repositories
from scheduling_hub.models import Repo
from scheduling_hub.pipelines import promote, sync
from scheduling_hub.steps import guarded, pull_branch, repo_lock


class Clones(NamedTuple):
    primary: Repo
    other: Path
    remote: Path


def git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=path, capture_output=True, encoding="utf-8", check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.rstrip("\n")


def save(path: Path, name: str, content: str) -> str:
    (path / name).write_text(content + "\n", encoding="utf-8")
    git(path, "add", "--", name)
    git(path, "commit", "-m", f"Editar {name}")
    return git(path, "rev-parse", "HEAD")


@pytest.fixture
def clones(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Clones:
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Pruebas")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "pruebas@example.test")

    remote = tmp_path / "remoto.git"
    primary = tmp_path / "notas locales"
    other = tmp_path / "otro clon"
    git(tmp_path, "init", "--bare", "--initial-branch=main", str(remote))
    git(tmp_path, "clone", str(remote), str(primary))
    (primary / "note.md").write_text("Inicial\n", encoding="utf-8")
    save(primary, "remove.md", "Para eliminar")
    git(primary, "add", "--", "note.md")
    git(primary, "commit", "-m", "Agregar nota inicial")
    git(primary, "push", "--set-upstream", "origin", "main")
    git(tmp_path, "clone", str(remote), str(other))
    return Clones(Repo("notas", primary), other, remote)


def test_sync_skip(clones: Clones) -> None:
    result = sync.run(clones.primary)
    assert result.ok, result.error
    assert result.data["action"] == "skip"
    assert result.data["commits"] == 0
    assert result.data["dirty"] is False


def test_sync_pushes_updates_and_already_staged_deletions_separately(clones: Clones) -> None:
    repo = clones.primary
    (repo.path / "note.md").write_text("Cambio local\n", encoding="utf-8")
    (repo.path / "[new].md").write_text("Nota nueva\n", encoding="utf-8")
    git(repo.path, "rm", "--", "remove.md")
    assert guarded(repo, "status").data["dirty"] is True
    result = sync.run(repo)

    assert result.ok, result.error
    assert result.data["action"] == "push"
    assert result.data["commits"] == 2
    assert git(clones.remote, "rev-parse", "main") == git(repo.path, "rev-parse", "HEAD")
    assert git(repo.path, "log", "-1", "--format=%s", "HEAD^").startswith("Adding notes ")
    assert git(repo.path, "log", "-1", "--format=%s").startswith("deleted notes ")
    assert git(repo.path, "diff", "--name-only", "HEAD^^", "HEAD^").splitlines() == [
        "[new].md", "note.md",
    ]
    assert git(repo.path, "diff", "--name-status", "HEAD^", "HEAD") == "D\tremove.md"
    assert sync.run(repo).data["action"] == "skip"


def test_sync_publishes_new_source_branch(clones: Clones) -> None:
    repo = clones.primary
    git(repo.path, "switch", "-c", "notes/new")
    result = sync.run(repo)
    assert result.ok, result.error
    assert result.data["action"] == "push"
    assert git(repo.path, "rev-parse", "--abbrev-ref", "@{upstream}") == "origin/notes/new"


def test_sync_pulls_fast_forward(clones: Clones) -> None:
    remote_head = save(clones.other, "note.md", "Cambio remoto")
    git(clones.other, "push")

    result = sync.run(clones.primary)
    assert result.ok, result.error
    assert result.data["action"] == "pull"
    assert git(clones.primary.path, "rev-parse", "HEAD") == remote_head


@pytest.mark.parametrize(("branch", "active"), [("test", False), ("prod", True)])
def test_cli_pulls_named_local_branch(
    clones: Clones, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str], branch: str, active: bool,
) -> None:
    repo = clones.primary
    base = git(repo.path, "rev-parse", "HEAD")
    git(repo.path, "branch", branch)
    if active:
        git(repo.path, "switch", branch)
    else:
        (repo.path / "note.md").write_text("Edición local\n", encoding="utf-8")

    git(clones.other, "switch", "-c", branch)
    remote_head = save(clones.other, "note.md", "Cambio remoto")
    git(clones.other, "push", "origin", branch)
    registry = tmp_path / "registry.yml"
    registry.write_text("repos:\n  notas: {path: notas locales}\n", encoding="utf-8")
    monkeypatch.setenv("HUB_REGISTRY", str(registry))
    monkeypatch.setenv("HUB_WORKSPACE", str(tmp_path))

    assert main(["pull", "--repo", repo.name, "--branch", branch]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"]
    assert result["data"] == {"branch": branch, "upstream": f"refs/remotes/origin/{branch}"}
    assert git(repo.path, "rev-parse", branch) == remote_head
    assert git(repo.path, "rev-parse", f"origin/{branch}") == remote_head
    assert git(repo.path, "branch", "--show-current") == (branch if active else "main")
    assert git(repo.path, "rev-parse", "HEAD") == (remote_head if active else base)
    content = "Cambio remoto\n" if active else "Edición local\n"
    assert (repo.path / "note.md").read_text(encoding="utf-8") == content


def test_pull_named_branch_rejects_divergence(clones: Clones) -> None:
    repo = clones.primary
    git(repo.path, "switch", "-c", "test")
    local_head = save(repo.path, "note.md", "Cambio local")
    git(repo.path, "switch", "main")
    git(clones.other, "switch", "-c", "test")
    remote_head = save(clones.other, "note.md", "Cambio remoto")
    git(clones.other, "push", "origin", "test")

    result = pull_branch(repo, "test")
    assert not result.ok
    assert git(repo.path, "rev-parse", "test") == local_head
    assert git(repo.path, "branch", "--show-current") == "main"
    assert git(clones.remote, "rev-parse", "test") == remote_head


def test_sync_rebases_local_changes_then_pushes(clones: Clones) -> None:
    repo = clones.primary
    (repo.path / "local.md").write_text("Cambio local\n", encoding="utf-8")
    remote_head = save(clones.other, "note.md", "Cambio remoto")
    git(clones.other, "push")

    result = sync.run(repo)
    assert result.ok, result.error
    assert result.data["action"] == "rebase"
    assert git(repo.path, "rev-parse", "HEAD^") == remote_head
    assert git(repo.path, "rev-parse", "HEAD") == git(clones.remote, "rev-parse", "main")
    assert (repo.path / "local.md").is_file()


def test_sync_rescues_conflicting_work_and_preserves_main(clones: Clones) -> None:
    repo = clones.primary
    local = save(repo.path, "note.md", "Cambio local")
    remote = save(clones.other, "note.md", "Cambio remoto")
    git(clones.other, "push")

    result = sync.run(repo)
    assert result.ok, result.error
    assert result.data["action"] == "rescue"
    branch = str(result.data["rescue_branch"])
    assert branch.startswith("rescue/main-")
    assert git(clones.remote, "rev-parse", branch) == local
    assert git(clones.remote, "rev-parse", "main") == remote
    assert git(repo.path, "rev-parse", "HEAD") == local
    assert git(repo.path, "status", "--porcelain") == ""
    assert sync.run(repo).data["rescue_branch"] == branch


def test_sync_skips_reserved_branch_and_direct_push_rejects_reserved_upstream(
    clones: Clones,
) -> None:
    repo = clones.primary
    git(repo.path, "push", "origin", "main:refs/heads/test")
    git(repo.path, "switch", "test")
    (repo.path / "note.md").write_text("Sin publicar\n", encoding="utf-8")
    assert sync.run(repo).data["reason"] == "rama reservada"
    assert not guarded(repo, "commit").ok
    assert git(repo.path, "status", "--porcelain") == " M note.md"

    git(repo.path, "switch", "main")
    git(repo.path, "branch", "--set-upstream-to", "origin/test")
    old_test = git(clones.remote, "rev-parse", "test")
    save(repo.path, "note.md", "Cambio local")
    assert not guarded(repo, "push").ok
    assert git(clones.remote, "rev-parse", "test") == old_test


def test_busy_repository_returns_a_result(clones: Clones) -> None:
    with repo_lock(clones.primary.path) as acquired:
        assert acquired
        result = sync.run(clones.primary)
        assert result.busy
        assert not result.ok
    assert sync.run(clones.primary).ok


def test_promote_test_merges_other_branches_after_a_conflict(
    clones: Clones, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    repo = clones.primary
    git(repo.path, "switch", "-c", "test")
    test = save(repo.path, "note.md", "Cambio de pruebas")
    git(repo.path, "push", "origin", "test")
    git(repo.path, "push", "origin", "main:refs/heads/prod")
    git(repo.path, "switch", "-c", "notes/conflict", "main")
    save(repo.path, "note.md", "Cambio incompatible")
    git(repo.path, "push", "origin", "notes/conflict")
    git(repo.path, "switch", "-c", "notes/ok", "main")
    working = save(repo.path, "valid.md", "Cambio compatible")
    git(repo.path, "push", "origin", "notes/ok")
    git(repo.path, "switch", "-c", "rescue/notes", "main")
    save(repo.path, "rescued.md", "Para revisión")
    git(repo.path, "push", "origin", "rescue/notes")
    git(repo.path, "switch", "main")
    (repo.path / "untracked.md").write_text("Cambio local\n", encoding="utf-8")

    result = promote.run(repo, "test")
    assert not result.ok
    assert result.data == {"to": "test", "merged": ["notes/ok"], "conflicts": ["notes/conflict"]}
    assert git(clones.remote, "show", "-s", "--format=%P", "test") == f"{test} {working}"
    assert git(repo.path, "branch", "--show-current") == "main"
    assert git(repo.path, "status", "--porcelain") == "?? untracked.md"
    assert git(repo.path, "worktree", "list", "--porcelain").count("worktree ") == 1

    retried = promote.run(repo, "test")
    assert retried.data["merged"] == []
    assert retried.data["conflicts"] == ["notes/conflict"]


def test_promote_prod_only_fast_forwards(clones: Clones, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    repo = clones.primary
    git(repo.path, "push", "origin", "main:refs/heads/prod")
    git(repo.path, "switch", "-c", "test")
    test = save(repo.path, "note.md", "Validado")
    git(repo.path, "push", "origin", "test")

    result = promote.run(repo, "prod")
    assert result.ok, result.error
    assert git(clones.remote, "rev-parse", "prod") == test
    assert promote.run(repo, "prod").data["action"] == "skip"

    git(repo.path, "switch", "prod")
    prod = save(repo.path, "note.md", "Cambio sin pasar por pruebas")
    git(repo.path, "push", "origin", "prod")
    rejected = promote.run(repo, "prod")
    assert not rejected.ok
    assert "fast-forward" in (rejected.error or "")
    assert git(clones.remote, "rev-parse", "prod") == prod


def test_promotion_rejects_local_execution(clones: Clones, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    result = promote.run(clones.primary, "test")
    assert not result.ok
    assert "GitHub Actions" in (result.error or "")


def test_promotion_selects_github_destinations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = tmp_path / "registry.yml"
    registry.write_text(
        "repos:\n"
        "  wiki: {path: wiki-local, github: owner/wiki}\n"
        "  hub: {path: hub-local, github: owner/hub}\n"
        "  local: {}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HUB_REGISTRY", str(registry))

    assert promotion_repositories("all") == ["owner/wiki", "owner/hub"]
    assert promotion_repositories("owner/wiki") == ["owner/wiki"]


def test_cli_reports_each_repo_even_on_error(
    clones: Clones, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    registry = tmp_path / "registry.yaml"
    registry.write_text(
        "workspace: sin-repos\nrepos:\n  ausente: {}\n  notas:\n    path: notas locales\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HUB_REGISTRY", str(registry))
    monkeypatch.setenv("HUB_WORKSPACE", str(tmp_path))

    assert load_registry().repos["notas"] == clones.primary
    assert main(["sync", "--repo", "all"]) == 1
    failed, succeeded = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert set(failed) == {"repo", "step", "ok", "busy", "error", "data"}
    assert (failed["repo"], failed["ok"]) == ("ausente", False)
    assert (succeeded["repo"], succeeded["ok"]) == ("notas", True)
    assert succeeded["data"]["action"] == "skip"
