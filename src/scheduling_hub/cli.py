import argparse
import json
from dataclasses import asdict

from scheduling_hub.config import load_registry
from scheduling_hub.models import StepResult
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


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        registry = load_registry()
    except ValueError as error:
        parser.error(str(error))

    if args.repo == "all":
        repos = registry.repos.values()
    elif args.repo in registry.repos:
        repos = [registry.repos[args.repo]]
    else:
        result = StepResult(args.repo, args.step, ok=False, error="Repositorio no registrado.")
        print(json.dumps(
            asdict(result),
            indent=2 if args.pretty else None,
            ensure_ascii=not args.pretty,
            ))
        return 1

    failed = False
    for repo in repos:
        if args.step == "sync":
            result = sync.run(repo)
        elif args.step == "promote":
            result = promote.run(repo, args.to)
        elif args.step == "pull" and args.branch is not None:
            result = pull_branch(repo, args.branch)
        else:
            result = guarded(repo, args.step)

        print(json.dumps(
            asdict(result),
            indent=2 if args.pretty else None,
            ensure_ascii=not args.pretty,
        ))
        failed |= not result.ok

    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
