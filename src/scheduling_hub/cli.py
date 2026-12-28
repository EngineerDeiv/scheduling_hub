import argparse
import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict
from functools import partial

from scheduling_hub.config import load_registry
from scheduling_hub.models import Registry, Repo, StepResult
from scheduling_hub.pipelines import promote, sync
from scheduling_hub.steps import STEPS, guarded, pull_branch


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sch-hub")
    commands = parser.add_subparsers(dest="step", required=True)
    for step in (*STEPS, "sync", "promote"):
        command = commands.add_parser(step)
        command.add_argument(
            "--pretty", "--ch",
            dest="pretty",
            action="store_true",
            help="Mostrar JSON con sangría",
        )
        command.add_argument("--repo", "-r", required=True, metavar="all|NOMBRE")
        if step == "promote":
            command.add_argument("--to", required=True, choices=("test", "prod"))
        elif step == "pull":
            command.add_argument(
                "--branch", metavar="RAMA",
                help="Actualizar la rama local desde la remota del mismo nombre",
            )
    return parser


def command_results(
    registry: Registry, name: str, step: str, operation: Callable[[Repo], StepResult],
) -> Iterator[StepResult]:
    if name == "all":
        yield from map(operation, registry.repos.values())
    elif (repo := registry.repos.get(name)) is not None:
        yield operation(repo)
    else:
        yield StepResult(name, step, ok=False, error="Repositorio no registrado.")


def print_results(results: Iterable[StepResult], *, pretty: bool) -> int:
    failed = False
    for result in results:
        print(
            json.dumps(asdict(result), indent=2 if pretty else None, ensure_ascii=not pretty),
            flush=True,
        )
        failed |= not result.ok
    return int(failed)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        registry = load_registry()
    except ValueError as error:
        parser.error(str(error))

    if args.step == "sync":
        operation = sync.run
    elif args.step == "promote":
        operation = partial(promote.run, to=args.to)
    elif args.step == "pull" and args.branch is not None:
        operation = partial(pull_branch, branch=args.branch)
    else:
        operation = partial(guarded, step=args.step)

    results = command_results(registry, args.repo, args.step, operation)
    return print_results(results, pretty=args.pretty)


if __name__ == "__main__":
    raise SystemExit(main())
