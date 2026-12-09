import argparse
import shlex
import subprocess
import sys
from scheduling_hub.config import load_registry


def main() -> int:
    parser = argparse.ArgumentParser(description="Sincronizar varios repositorios")
    parser.add_argument("repos", nargs="*", metavar="REPO")
    args = parser.parse_args()
    repos = args.repos or list(load_registry().repos)

    processes = []
    for repo in repos:
        command = ["scheduling-hub", "sync", "--repo", repo, "--chk"]
        sys.stdout.write(f"$ {shlex.join(command)}\n")
        sys.stdout.flush()
        processes.append(subprocess.Popen(command))

    exit_codes = [process.wait() for process in processes]
    return int(any(exit_codes))


if __name__ == "__main__":
    raise SystemExit(main())