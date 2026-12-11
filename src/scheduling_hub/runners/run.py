import argparse
import shlex
import subprocess
import sys
from scheduling_hub.config import load_registry


def sync_all() -> int:
    parser = argparse.ArgumentParser(description="Sincronizar varios repositorios")
    parser.add_argument("repos", nargs="*", metavar="REPO")
    repos = list(load_registry().repos)

    processes = []
    for repo in repos:
        command = ["sch-hub", "sync", "--repo", repo, "--ch"]
        sys.stdout.write(f"$ {shlex.join(command)}\n")
        sys.stdout.flush()
        processes.append(subprocess.Popen(command))

    exit_codes = [process.wait() for process in processes]
    return int(any(exit_codes))

def check_status() -> int:
    parser = argparse.ArgumentParser(description="Descargar referencias y consultar el estado")
    parser.add_argument("repos", nargs="*", metavar="REPO")
    args = parser.parse_args()
    repos = args.repos or list(load_registry().repos)

    failed = False
    for repo in repos:
        for step in ("fetch", "status"):
            command = ["sch-hub", step, "--repo", repo, "--ch"]
            sys.stdout.write(f"$ {shlex.join(command)}\n")
            sys.stdout.flush()

            result = subprocess.run(command, check=False)
            if result.returncode != 0:
                failed = True
                break

    return int(failed)





"""
# Actualizar la rama de trabajo activa desde su seguimiento

scheduling-hub fetch --repo wiki --ch
scheduling-hub pull --repo wiki --ch

# Descargar y avanzar una rama local concreta

scheduling-hub pull --repo wiki --branch test --ch
scheduling-hub pull --repo wiki --branch prod --ch

"""