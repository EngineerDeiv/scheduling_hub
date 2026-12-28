import os
import re
from pathlib import Path

import yaml

from scheduling_hub.models import Registry, Repo


_GITHUB_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def _registry_path() -> Path:
    override = os.environ.get("HUB_REGISTRY")
    if override:
        return Path(override).expanduser().resolve()

    project = Path(__file__).resolve().parents[2]
    for directory in (Path.cwd(), project):
        for name in ("registry.yml", "registry.yaml"):
            path = directory / name
            if path.is_file():
                return path
    return Path.cwd() / "registry.yml"


def load_registry() -> Registry:
    path = _registry_path()
    try:
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise ValueError(f"No se pudo leer el registro {path}: {error}") from error

    if not isinstance(config, dict) or not isinstance(config.get("repos"), dict):
        raise ValueError("El registro debe contener un mapa 'repos'.")

    override = os.environ.get("HUB_WORKSPACE")
    workspace_value = config.get("workspace", "..")
    if override:
        workspace = Path(override).expanduser()
    elif isinstance(workspace_value, str) and workspace_value:
        workspace = path.parent / Path(workspace_value).expanduser()
    else:
        raise ValueError("El valor de 'workspace' debe ser una ruta.")

    repos: dict[str, Repo] = {}
    for name, options in config["repos"].items():
        if not isinstance(name, str) or not name or name == "all":
            raise ValueError(f"Nombre de repositorio inválido: {name!r}.")
        if options is None:
            options = {}
        if not isinstance(options, dict):
            raise ValueError(f"La configuración de {name!r} debe ser un mapa.")
        location = options.get("path", name)
        if not isinstance(location, str) or not location:
            raise ValueError(f"La ruta de {name!r} debe ser un texto.")
        github = options.get("github")
        if github is not None and (
            not isinstance(github, str) or not _GITHUB_REPOSITORY.fullmatch(github)
        ):
            raise ValueError(f"El destino GitHub de {name!r} debe tener el formato owner/repo.")
        checkout = (workspace / Path(location).expanduser()).resolve()
        repos[name] = Repo(name, checkout, github=github)

    return Registry(repos)


def promotion_repositories(selection: str) -> list[str]:
    if selection != "all":
        if not _GITHUB_REPOSITORY.fullmatch(selection):
            raise ValueError("Indica all o un destino GitHub con el formato owner/repo.")
        return [selection]

    repositories = list(dict.fromkeys(
        repo.github for repo in load_registry().repos.values() if repo.github is not None
    ))
    if not repositories:
        raise ValueError("El registro no contiene repositorios con un destino GitHub.")
    return repositories
