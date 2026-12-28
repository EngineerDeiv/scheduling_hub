import argparse
import shlex
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial

from scheduling_hub.cli import command_results, print_results
from scheduling_hub.config import load_registry
from scheduling_hub.models import Registry
from scheduling_hub.pipelines import sync
from scheduling_hub.steps import guarded


def _selection(description: str) -> tuple[Registry, list[str]]:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("repos", nargs="*", metavar="REPO")
    args = parser.parse_args()
    try:
        registry = load_registry()
    except ValueError as error:
        parser.error(str(error))
    return registry, args.repos or list(registry.repos)


def _print_command(step: str, repo: str) -> None:
    command = ["sch-hub", step, "--repo", repo, "--ch"]
    print(f"$ {shlex.join(command)}", flush=True)


def sync_all() -> int:
    registry, repos = _selection("Sincronizar varios repositorios")
    if "all" in repos:
        explicit_repos = (repo for repo in repos if repo != "all")
        repos = [*registry.repos, *explicit_repos]

    with ThreadPoolExecutor() as executor:
        jobs = []
        for repo in dict.fromkeys(repos):
            _print_command("sync", repo)
            results = command_results(registry, repo, "sync", sync.run)
            jobs.append(executor.submit(list, results))
        results = (result for job in as_completed(jobs) for result in job.result())
        return print_results(results, pretty=True)


def check_status() -> int:
    registry, repos = _selection("Descargar referencias y consultar el estado")
    failed = False
    for repo in repos:
        for step in ("fetch", "status"):
            _print_command(step, repo)
            results = command_results(registry, repo, step, partial(guarded, step=step))
            if print_results(results, pretty=True):
                failed = True
                break

    return int(failed)
